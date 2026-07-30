import io
import pandas as pd
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from app.models.models import License, ActivityLog, PAYMENT_TERMS
from app.schemas.schemas import LicenseCSVPreviewRow, CSVImportResult

# ─── Column mapping ──────────────────────────────────────────────────────────
COLUMN_ALIASES = {
    "product_title":     ["product title", "product", "license name"],
    "total_licenses":    ["total licenses", "total", "total license"],
    "expired_licenses":  ["expired licenses", "expired"],
    "assigned_licenses": ["assigned licenses", "assigned"],
    "purchase_date":     ["purchase date", "purchased"],
    "payment_term":      ["payment term", "term"],
    "renewal_date":      ["renewal date", "renewal", "renewal expiry"],
    "unit_cost":         ["unit cost", "cost", "price"],
    "vendor_name":       ["vendor name", "vendor"],
    "primary_contact":   ["primary contact", "contact"],
    "vendor_email":      ["vendor email", "email"],
    "vendor_phone":      ["vendor phone", "phone"],
}

# Only these four are mandatory — matches the Add/Edit License form's required fields.
REQUIRED_COLUMNS = {"product_title", "total_licenses", "purchase_date", "renewal_date"}

COLUMN_LABELS = {
    "product_title": "Product Title", "total_licenses": "Total Licenses",
    "expired_licenses": "Expired Licenses", "assigned_licenses": "Assigned Licenses",
    "purchase_date": "Purchase Date", "payment_term": "Payment Term",
    "renewal_date": "Renewal Date", "unit_cost": "Unit Cost", "vendor_name": "Vendor Name",
    "primary_contact": "Primary Contact", "vendor_email": "Vendor Email", "vendor_phone": "Vendor Phone",
}

DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"]
DATE_FORMATS_LABEL = "YYYY-MM-DD, DD/MM/YYYY, MM/DD/YYYY, DD-MM-YYYY, or YYYY/MM/DD"


def _normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename_map = {}
    lowered = {c.lower().strip(): c for c in df.columns}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in [canonical] + aliases:
            if alias.lower() in lowered:
                rename_map[lowered[alias.lower()]] = canonical
                break
    return df.rename(columns=rename_map)


def _parse_date(val) -> Tuple[Optional[date], bool]:
    if val is None or (isinstance(val, float) and pd.isna(val)) or str(val).strip() == "":
        return None, False
    for fmt in DATE_FORMATS:
        try:
            return pd.to_datetime(str(val).strip(), format=fmt).date(), True
        except Exception:
            continue
    return None, False


def _safe_str(val) -> Optional[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    return s if s else None


def _safe_int(val) -> Optional[int]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        return int(float(str(val).replace(",", "").strip()))
    except (ValueError, TypeError):
        return None


def _safe_decimal(val) -> Optional[Decimal]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        cleaned = str(val).replace(",", "").replace("$", "").replace("₹", "").strip()
        return Decimal(cleaned) if cleaned else None
    except InvalidOperation:
        return None


def preview_csv(file_bytes: bytes) -> List[LicenseCSVPreviewRow]:
    try:
        df = pd.read_csv(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ValueError(f"File format is invalid — could not parse CSV file: {exc}")

    if df.empty or len(df.columns) == 0:
        raise ValueError("File format is invalid — the CSV file appears to be empty.")

    df = _normalise_columns(df)

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        missing_labels = ", ".join(COLUMN_LABELS[c] for c in sorted(missing))
        raise ValueError(
            f"Required column is missing: {missing_labels}. "
            f"Required columns are: Product Title, Total Licenses, Purchase Date, Renewal Date."
        )

    for col in COLUMN_ALIASES:
        if col not in df.columns:
            df[col] = None

    seen_keys = set()
    rows: List[LicenseCSVPreviewRow] = []

    for i, row in df.iterrows():
        row_num = int(i) + 2   # +1 for header row, +1 for 1-indexing
        preview = LicenseCSVPreviewRow(
            row               = row_num,
            product_title     = _safe_str(row.get("product_title")) or "",
            total_licenses    = _safe_str(row.get("total_licenses")),
            expired_licenses  = _safe_str(row.get("expired_licenses")),
            assigned_licenses = _safe_str(row.get("assigned_licenses")),
            purchase_date     = _safe_str(row.get("purchase_date")),
            payment_term      = _safe_str(row.get("payment_term")),
            renewal_date      = _safe_str(row.get("renewal_date")),
            unit_cost         = _safe_str(row.get("unit_cost")),
            vendor_name       = _safe_str(row.get("vendor_name")),
            primary_contact   = _safe_str(row.get("primary_contact")),
            vendor_email      = _safe_str(row.get("vendor_email")),
            vendor_phone      = _safe_str(row.get("vendor_phone")),
            is_valid          = True,
        )

        errors = []

        if not preview.product_title:
            errors.append(f"Row {row_num}: Product Title is required.")

        total    = _safe_int(preview.total_licenses)
        assigned = _safe_int(preview.assigned_licenses) if preview.assigned_licenses else 0
        expired  = _safe_int(preview.expired_licenses) if preview.expired_licenses else 0

        if not preview.total_licenses:
            errors.append(f"Row {row_num}: Total Licenses is required.")
        elif total is None:
            errors.append(f"Row {row_num}: Total Licenses must be a valid number (got '{preview.total_licenses}').")
        elif total < 0:
            errors.append(f"Row {row_num}: Total Licenses cannot be negative.")

        if preview.assigned_licenses and assigned is None:
            errors.append(f"Row {row_num}: Assigned Licenses must be a valid number (got '{preview.assigned_licenses}').")
        elif assigned is not None and assigned < 0:
            errors.append(f"Row {row_num}: Assigned Licenses cannot be negative.")

        if preview.expired_licenses and expired is None:
            errors.append(f"Row {row_num}: Expired Licenses must be a valid number (got '{preview.expired_licenses}').")
        elif expired is not None and expired < 0:
            errors.append(f"Row {row_num}: Expired Licenses cannot be negative.")

        # Over-assignment (Assigned + Expired > Total) is allowed by design and
        # is NOT treated as an error — it's a real-world scenario.

        if not preview.purchase_date:
            errors.append(f"Row {row_num}: Purchase Date is required.")
        else:
            purchase_parsed, purchase_ok = _parse_date(preview.purchase_date)
            if not purchase_ok:
                errors.append(f"Row {row_num}: Purchase Date is invalid (got '{preview.purchase_date}'; expected {DATE_FORMATS_LABEL}).")

        if not preview.renewal_date:
            errors.append(f"Row {row_num}: Renewal Date is required.")
        else:
            renewal_parsed, renewal_ok = _parse_date(preview.renewal_date)
            if not renewal_ok:
                errors.append(f"Row {row_num}: Renewal Date is invalid (got '{preview.renewal_date}'; expected {DATE_FORMATS_LABEL}).")

        if preview.purchase_date and preview.renewal_date:
            p_date, p_ok = _parse_date(preview.purchase_date)
            r_date, r_ok = _parse_date(preview.renewal_date)
            if p_ok and r_ok and p_date > r_date:
                errors.append(f"Row {row_num}: Purchase Date cannot be after Renewal Date.")

        if preview.payment_term and preview.payment_term not in PAYMENT_TERMS:
            errors.append(f"Row {row_num}: Payment Term is invalid (got '{preview.payment_term}'; expected one of {', '.join(PAYMENT_TERMS)}).")

        if preview.unit_cost:
            unit_cost_val = _safe_decimal(preview.unit_cost)
            if unit_cost_val is None:
                errors.append(f"Row {row_num}: Unit Cost must be a valid number (got '{preview.unit_cost}').")
            elif unit_cost_val < 0:
                errors.append(f"Row {row_num}: Unit Cost cannot be negative.")

        # In-file duplicate detection: same Product Title + Vendor Name pair
        # appearing more than once within this CSV.
        key = (preview.product_title.strip().lower(), (preview.vendor_name or "").strip().lower())
        if preview.product_title and key in seen_keys:
            preview.is_duplicate = True
        seen_keys.add(key)

        if errors:
            preview.is_valid = False
            preview.error = " ".join(errors)

        rows.append(preview)

    return rows


def import_csv(
    db: Session,
    rows: List[LicenseCSVPreviewRow],
    on_duplicate: str = "skip",
) -> CSVImportResult:
    imported = updated = skipped = invalid = 0
    errors: List[str] = []

    for row in rows:
        if not row.is_valid:
            invalid += 1
            errors.append(row.error if row.error and row.error.startswith(f"Row {row.row}:") else f"Row {row.row}: {row.error}")
            continue

        try:
            purchase_date, _ = _parse_date(row.purchase_date)
            renewal_date, _  = _parse_date(row.renewal_date)
            total    = _safe_int(row.total_licenses)
            assigned = _safe_int(row.assigned_licenses) or 0
            expired  = _safe_int(row.expired_licenses) or 0
            unit_cost = _safe_decimal(row.unit_cost)
            vendor_name = row.vendor_name.strip() if row.vendor_name else None

            query = db.query(License).filter(License.product_title.ilike(row.product_title.strip()))
            if vendor_name:
                query = query.filter(License.vendor_name.ilike(vendor_name))
            else:
                query = query.filter(License.vendor_name.is_(None))
            existing = query.first()

            if existing:
                if on_duplicate == "update":
                    existing.total_licenses    = total
                    existing.assigned_licenses = assigned
                    existing.expired_licenses  = expired
                    existing.purchase_date     = purchase_date
                    existing.payment_term      = _safe_str(row.payment_term)
                    existing.renewal_date      = renewal_date
                    existing.unit_cost         = unit_cost
                    existing.primary_contact   = _safe_str(row.primary_contact)
                    existing.vendor_email      = _safe_str(row.vendor_email)
                    existing.vendor_phone      = _safe_str(row.vendor_phone)
                    db.commit()
                    updated += 1
                else:
                    skipped += 1
            else:
                db.add(License(
                    product_title     = row.product_title.strip(),
                    vendor_name       = vendor_name,
                    total_licenses    = total,
                    assigned_licenses = assigned,
                    expired_licenses  = expired,
                    purchase_date     = purchase_date,
                    payment_term      = _safe_str(row.payment_term),
                    renewal_date      = renewal_date,
                    unit_cost         = unit_cost,
                    primary_contact   = _safe_str(row.primary_contact),
                    vendor_email      = _safe_str(row.vendor_email),
                    vendor_phone      = _safe_str(row.vendor_phone),
                ))
                db.commit()
                imported += 1
        except Exception as exc:
            db.rollback()
            invalid += 1
            errors.append(f"Row {row.row}: CSV import failed on row {row.row} because of a database constraint violation ({exc}).")

    db.add(ActivityLog(
        action      = "LICENSE_CSV_IMPORT",
        description = f"Imported {imported}, Updated {updated}, Skipped {skipped}, Invalid {invalid} licenses",
    ))
    db.commit()

    return CSVImportResult(imported=imported, updated=updated, skipped=skipped, invalid=invalid, errors=errors)


def export_csv(db: Session) -> bytes:
    """Export all licenses as UTF-8 CSV bytes, including calculated fields."""
    licenses = db.query(License).order_by(License.product_title.asc()).all()
    rows = []
    for l in licenses:
        available = l.total_licenses - (l.assigned_licenses or 0) - (l.expired_licenses or 0)
        days_left = (l.renewal_date - date.today()).days
        divisor = {"Monthly": 1, "Quarterly": 3, "Half Yearly": 6, "Yearly": 12}.get(l.payment_term or "Monthly", 1)
        monthly_cost = (l.unit_cost / divisor) if l.unit_cost is not None else None

        rows.append({
            "Product Title":      l.product_title,
            "Total Licenses":     l.total_licenses,
            "Expired Licenses":   l.expired_licenses or 0,
            "Assigned Licenses":  l.assigned_licenses or 0,
            "Available Licenses": available,
            "Purchase Date":      str(l.purchase_date),
            "Payment Term":       l.payment_term or "",
            "Renewal Date":       str(l.renewal_date),
            "Days Left":          days_left,
            "Unit Cost":          str(l.unit_cost) if l.unit_cost is not None else "",
            "Monthly Unit Cost":  str(monthly_cost) if monthly_cost is not None else "",
            "Vendor Name":        l.vendor_name or "",
            "Primary Contact":    l.primary_contact or "",
            "Vendor Email":       l.vendor_email or "",
            "Vendor Phone":       l.vendor_phone or "",
        })

    df = pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False)

    db.add(ActivityLog(action="LICENSE_CSV_EXPORT", description=f"Exported {len(rows)} licenses"))
    db.commit()

    return buf.getvalue().encode("utf-8")
