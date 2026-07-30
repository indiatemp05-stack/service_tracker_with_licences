from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from typing import List
from datetime import date, datetime, timedelta, timezone

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import ActivityLog, EmailLog, AppSettings, Service, License
from app.schemas.schemas import (
    DashboardStats, LicenseDashboardStats, CombinedDashboardStats,
    SettingsUpdate, SettingsResponse,
    ActivityLogResponse, EmailLogResponse,
    CSVPreviewRow, CSVImportResult, LicenseCSVPreviewRow,
)
from app.services import domain_service, csv_service, license_service, license_csv_service

router = APIRouter(tags=["app"])

IST = timezone(timedelta(hours=5, minutes=30))


def to_ist(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


# ─── Dashboard ───────────────────────────────────────────────────────────────

@router.get("/dashboard", response_model=DashboardStats)
def dashboard(db: Session = Depends(get_db), _: dict = Depends(get_current_user)):
    all_services = domain_service.get_all(db)

    healthy       = [s for s in all_services if s.expiry_status == "healthy"]
    expiring_soon = [s for s in all_services if s.expiry_status == "expiring_soon"]
    expired       = [s for s in all_services if s.expiry_status == "expired"]

    # Closest-expiring first, capped at 10 rows for the widget
    expiring_60 = sorted(
        [s for s in all_services if 0 <= s.days_remaining <= 60],
        key=lambda x: x.days_remaining,
    )[:10]

    recently_expired = sorted(
        [s for s in all_services if s.days_remaining < 0],
        key=lambda x: x.days_remaining,
        reverse=True,   # least negative = most recently expired
    )[:10]

    return DashboardStats(
        total            = len(all_services),
        healthy          = len(healthy),
        expiring_soon    = len(expiring_soon),
        expired          = len(expired),
        expiring_next_60 = expiring_60,
        recently_expired = recently_expired,
    )


def _compute_license_dashboard(db: Session) -> LicenseDashboardStats:
    all_licenses = license_service.get_all(db)

    expiring_soon = [l for l in all_licenses if l.expiry_status == "expiring_soon"]
    expired       = [l for l in all_licenses if l.expiry_status == "expired"]
    over_assigned = [l for l in all_licenses if (l.available_licenses or 0) < 0]

    total_products  = len(all_licenses)
    total_licenses  = sum(l.total_licenses for l in all_licenses)
    total_assigned  = sum(l.assigned_licenses or 0 for l in all_licenses)
    total_available = sum(l.available_licenses or 0 for l in all_licenses)
    expired_sum     = sum(l.expired_licenses or 0 for l in all_licenses)
    utilization     = round((total_assigned / total_licenses) * 100, 2) if total_licenses > 0 else 0.0

    # Sum of the absolute shortage across only the over-assigned products
    # (e.g. Available -5 and -2 => 7); products with zero/positive availability
    # are ignored entirely, per spec.
    total_over_used_licenses = sum(abs(l.available_licenses) for l in over_assigned)

    estimated_monthly_cost = sum(
        (l.monthly_unit_cost or 0) * l.total_licenses for l in all_licenses
    ) if all_licenses else 0

    expiring_60 = sorted(
        [l for l in all_licenses if 0 <= l.days_remaining <= 60],
        key=lambda x: x.days_remaining,
    )[:10]

    recently_expired = sorted(
        [l for l in all_licenses if l.days_remaining < 0],
        key=lambda x: x.days_remaining,
        reverse=True,
    )[:10]

    return LicenseDashboardStats(
        total_products         = total_products,
        total_licenses         = total_licenses,
        total_assigned         = total_assigned,
        total_available        = total_available,
        overall_utilization    = utilization,
        expired_licenses       = expired_sum,
        estimated_monthly_cost = estimated_monthly_cost,
        expiring_soon          = len(expiring_soon),
        expired                = len(expired),
        over_assigned          = len(over_assigned),
        total_over_used_licenses = total_over_used_licenses,
        expiring_next_60       = expiring_60,
        recently_expired       = recently_expired,
    )


@router.get("/licenses/dashboard", response_model=LicenseDashboardStats)
def license_dashboard(db: Session = Depends(get_db), _: dict = Depends(get_current_user)):
    return _compute_license_dashboard(db)


@router.get("/dashboard/combined", response_model=CombinedDashboardStats)
def combined_dashboard(db: Session = Depends(get_db), _: dict = Depends(get_current_user)):
    """Single call returning both the Services and Licenses dashboard sections."""
    services_stats = dashboard(db=db, _=_)
    licenses_stats = _compute_license_dashboard(db)
    return CombinedDashboardStats(services=services_stats, licenses=licenses_stats)


# ─── CSV Import — Services ───────────────────────────────────────────────────

@router.post("/import/preview", response_model=List[CSVPreviewRow])
async def preview_import(
    file: UploadFile = File(...),
    _: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contents = await file.read()
    try:
        rows = csv_service.preview_csv(contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Mark duplicates against live DB data
    for row in rows:
        if row.is_valid:
            existing = domain_service.get_duplicate(db, row.service_name, row.entity_name)
            row.is_duplicate = existing is not None

    return rows


@router.post("/import", response_model=CSVImportResult)
async def import_csv(
    file: UploadFile = File(...),
    on_duplicate: str = Form("skip"),
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    contents = await file.read()
    try:
        rows = csv_service.preview_csv(contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return csv_service.import_csv(db, rows, on_duplicate=on_duplicate)


@router.get("/export")
def export_csv(db: Session = Depends(get_db), _: dict = Depends(get_current_user)):
    csv_bytes = csv_service.export_csv(db)
    return Response(
        content     = csv_bytes,
        media_type  = "text/csv",
        headers     = {"Content-Disposition": "attachment; filename=services_export.csv"},
    )


# Alias kept for clarity now that Licenses has its own export button ("Export CSV" -> per-module).
@router.get("/export/services")
def export_services_csv(db: Session = Depends(get_db), _: dict = Depends(get_current_user)):
    return export_csv(db=db, _=_)


# ─── CSV Import/Export — Licenses ────────────────────────────────────────────

@router.post("/licenses/import/preview", response_model=List[LicenseCSVPreviewRow])
async def preview_license_import(
    file: UploadFile = File(...),
    _: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contents = await file.read()
    try:
        rows = license_csv_service.preview_csv(contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    for row in rows:
        if row.is_valid:
            existing = license_service.get_duplicate(db, row.product_title, row.vendor_name)
            row.is_duplicate = existing is not None

    return rows


@router.post("/licenses/import", response_model=CSVImportResult)
async def import_license_csv(
    file: UploadFile = File(...),
    on_duplicate: str = Form("skip"),
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    contents = await file.read()
    try:
        rows = license_csv_service.preview_csv(contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return license_csv_service.import_csv(db, rows, on_duplicate=on_duplicate)


@router.get("/licenses/export")
def export_license_csv(db: Session = Depends(get_db), _: dict = Depends(get_current_user)):
    csv_bytes = license_csv_service.export_csv(db)
    return Response(
        content     = csv_bytes,
        media_type  = "text/csv",
        headers     = {"Content-Disposition": "attachment; filename=licenses_export.csv"},
    )


# ─── Settings ────────────────────────────────────────────────────────────────

@router.get("/settings", response_model=SettingsResponse)
def get_settings(db: Session = Depends(get_db), _: dict = Depends(get_current_user)):
    settings = db.query(AppSettings).first()
    return settings or SettingsResponse()


@router.put("/settings", response_model=SettingsResponse)
def update_settings(
    data: SettingsUpdate,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    settings = db.query(AppSettings).first()
    if not settings:
        settings = AppSettings()
        db.add(settings)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(settings, field, value)
    db.commit()
    db.refresh(settings)

    db.add(ActivityLog(action="SETTINGS_UPDATE", description="Settings updated"))
    db.commit()
    return settings


# ─── Logs ────────────────────────────────────────────────────────────────────

@router.get("/activity", response_model=List[ActivityLogResponse])
def get_activity(
    limit: int = 200,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    logs = db.query(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(limit).all()
    result = []
    for log in logs:
        entry = ActivityLogResponse.model_validate(log)
        entry.created_at = to_ist(log.created_at) or entry.created_at
        result.append(entry)
    return result


@router.get("/email-logs", response_model=List[EmailLogResponse])
def get_email_logs(
    limit: int = 200,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    logs = db.query(EmailLog).order_by(EmailLog.sent_at.desc()).limit(limit).all()
    result = []
    for log in logs:
        entry = EmailLogResponse.model_validate(log)
        entry.sent_at = to_ist(log.sent_at) or entry.sent_at
        if log.item_type == "license" and log.license_id:
            lic = db.query(License).filter(License.id == log.license_id).first()
            entry.product_title = lic.product_title if lic else None
            entry.entity_name   = lic.vendor_name    if lic else None
        else:
            svc = db.query(Service).filter(Service.id == log.service_id).first()
            entry.service_name = svc.service_name if svc else None
            entry.entity_name  = svc.entity_name  if svc else None
        result.append(entry)
    return result
