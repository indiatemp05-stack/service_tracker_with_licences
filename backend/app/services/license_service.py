"""
license_service.py

Handles all CRUD operations on the License table plus the derived-field
computation (Available Licenses, Days Left, Monthly Unit Cost, expiry
status) that runs on every record before it leaves the backend.

Mirrors domain_service.py's architecture and reuses the same NDA-on-disk
storage pattern, just namespaced under UPLOAD_DIR/licenses/<license_id>/.
"""
import shutil
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.models import License, ActivityLog, PAYMENT_TERM_MONTH_DIVISOR
from app.schemas.schemas import LicenseCreate, LicenseUpdate, LicenseResponse


# A license is "expiring soon" if it renews within the next 60 days —
# matches the Services module's threshold and reminder window.
EXPIRING_SOON_DAYS = 60


def compute_expiry_status(renewal: date, available: int) -> Tuple[str, int]:
    """
    Return (status_label, days_remaining) for a given renewal date.

    "over_assigned" takes priority over the renewal-date-based labels — a
    license that's over-assigned needs attention regardless of how far off
    its renewal is.
    """
    today = date.today()
    delta = (renewal - today).days
    if available is not None and available < 0:
        return "over_assigned", delta
    if delta < 0:
        return "expired", delta
    elif delta <= EXPIRING_SOON_DAYS:
        return "expiring_soon", delta
    else:
        return "healthy", delta


def compute_available(total: int, assigned: Optional[int], expired: Optional[int]) -> int:
    """
    Available Licenses = Total - Assigned - Expired.

    Over-assignment (Assigned + Expired > Total) is a real-world scenario and
    is intentionally allowed to produce a negative value here — it is never
    clamped to zero, so it can be surfaced (and flagged as "Over Assigned").
    """
    return total - (assigned or 0) - (expired or 0)


def compute_monthly_unit_cost(unit_cost: Optional[Decimal], payment_term: Optional[str]) -> Optional[Decimal]:
    """
    Normalise the entered Unit Cost (for the selected Payment Term) down to a
    monthly figure, used for all dashboard / cost aggregation calculations.
    """
    if unit_cost is None:
        return None
    divisor = PAYMENT_TERM_MONTH_DIVISOR.get(payment_term or "Monthly", 1)
    return unit_cost / divisor


def enrich(lic: License) -> LicenseResponse:
    """Attach computed fields before returning to the API layer."""
    available = compute_available(lic.total_licenses, lic.assigned_licenses, lic.expired_licenses)
    status, days = compute_expiry_status(lic.renewal_date, available)
    data = LicenseResponse.model_validate(lic)
    data.expiry_status = status
    data.days_remaining = days
    data.available_licenses = available
    data.monthly_unit_cost = compute_monthly_unit_cost(lic.unit_cost, lic.payment_term)
    return data


# ─── CRUD ────────────────────────────────────────────────────────────────────

def get_all(db: Session) -> List[LicenseResponse]:
    licenses = db.query(License).order_by(License.renewal_date.asc()).all()
    return [enrich(l) for l in licenses]


def get_by_id(db: Session, license_id: int) -> Optional[License]:
    return db.query(License).filter(License.id == license_id).first()


def get_duplicate(db: Session, product_title: str, vendor_name: Optional[str]) -> Optional[License]:
    """A duplicate is the same (product_title, vendor_name) pair, case-insensitive."""
    query = db.query(License).filter(License.product_title.ilike((product_title or "").strip()))
    if vendor_name:
        query = query.filter(License.vendor_name.ilike(vendor_name.strip()))
    else:
        query = query.filter(License.vendor_name.is_(None))
    return query.first()


def _license_label(lic: License) -> str:
    return f"{lic.product_title} — {lic.vendor_name}" if lic.vendor_name else lic.product_title


def create_license(db: Session, data: LicenseCreate) -> License:
    lic = License(**data.model_dump())
    db.add(lic)
    db.commit()
    db.refresh(lic)
    _log(db, "CREATE_LICENSE", f"Added license: {_license_label(lic)}")
    return lic


def update_license(db: Session, license_id: int, data: LicenseUpdate) -> Optional[License]:
    lic = get_by_id(db, license_id)
    if not lic:
        return None

    updates_payload = data.model_dump(exclude_unset=True)

    # Over-assignment (Assigned + Expired > Total) is allowed by design — the
    # only cross-field rule still enforced is date ordering, since a purchase
    # date after the renewal date is never meaningful.
    purchase_date = updates_payload.get("purchase_date", lic.purchase_date)
    renewal_date  = updates_payload.get("renewal_date", lic.renewal_date)
    if purchase_date and renewal_date and purchase_date > renewal_date:
        raise ValueError("Purchase Date cannot be after Renewal Date.")

    updates = []
    for field, value in updates_payload.items():
        old_value = getattr(lic, field)
        if old_value != value:
            updates.append(f"{field}: '{old_value}' → '{value}'")
            setattr(lic, field, value)

    if updates:
        lic.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(lic)
        _log(db, "UPDATE_LICENSE", f"Updated {_license_label(lic)}: " + ", ".join(updates))
    return lic


def delete_license(db: Session, license_id: int) -> bool:
    lic = get_by_id(db, license_id)
    if not lic:
        return False
    label = _license_label(lic)
    _clear_nda_files(license_id)
    db.delete(lic)
    db.commit()
    _log(db, "DELETE_LICENSE", f"Deleted license: {label}")
    return True


def bulk_delete(db: Session, ids: List[int]) -> int:
    for license_id in ids:
        _clear_nda_files(license_id)
    count = db.query(License).filter(License.id.in_(ids)).delete(synchronize_session=False)
    db.commit()
    _log(db, "BULK_DELETE_LICENSES", f"Deleted {count} licenses")
    return count


# ─── NDA Agreement (PDF) storage ─────────────────────────────────────────────
# Namespaced under UPLOAD_DIR/licenses/<license_id>/ so licenses never collide
# with services on disk, even though both reuse the exact same logic below.

def _upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR) / "licenses"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _license_upload_dir(license_id: int) -> Path:
    d = _upload_root() / str(license_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sanitize_filename(filename: str) -> str:
    name = Path(filename).name.strip()
    return name or "document.pdf"


def _clear_nda_files(license_id: int) -> None:
    d = _upload_root() / str(license_id)
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)


def get_nda_document_path(lic: License) -> Optional[Path]:
    if not lic.nda_document_filename:
        return None
    return _license_upload_dir(lic.id) / lic.nda_document_filename


def save_nda_document(db: Session, lic: License, filename: str, contents: bytes) -> License:
    _clear_nda_files(lic.id)

    safe_name = _sanitize_filename(filename)
    dest = _license_upload_dir(lic.id) / safe_name
    with open(dest, "wb") as f:
        f.write(contents)

    lic.nda_document_filename = safe_name
    lic.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(lic)
    _log(db, "UPLOAD_LICENSE_NDA_DOCUMENT", f"Uploaded NDA agreement '{safe_name}' for {_license_label(lic)}")
    return lic


def remove_nda_document(db: Session, lic: License) -> License:
    had_file = bool(lic.nda_document_filename)
    _clear_nda_files(lic.id)
    lic.nda_document_filename = None
    lic.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(lic)
    if had_file:
        _log(db, "DELETE_LICENSE_NDA_DOCUMENT", f"Removed NDA agreement for {_license_label(lic)}")
    return lic


# ─── Internal helper ─────────────────────────────────────────────────────────

def _log(db: Session, action: str, description: str):
    db.add(ActivityLog(action=action, description=description))
    db.commit()
