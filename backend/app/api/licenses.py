from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import ValidationError
from app.core.database import get_db
from app.core.security import get_current_user
from app.schemas.schemas import LicenseCreate, LicenseUpdate, LicenseResponse, LicenseBulkDeleteRequest
from app.services import license_service

router = APIRouter(prefix="/licenses", tags=["licenses"])


@router.get("", response_model=List[LicenseResponse])
def list_licenses(
    search: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    licenses = license_service.get_all(db)

    if search:
        s = search.lower()
        licenses = [
            lic for lic in licenses
            if s in (lic.product_title   or "").lower()
            or s in (lic.vendor_name     or "").lower()
            or s in (lic.primary_contact or "").lower()
            or s in (lic.vendor_email    or "").lower()
            or s in (lic.vendor_phone    or "").lower()
        ]

    if status_filter and status_filter != "all":
        licenses = [lic for lic in licenses if lic.expiry_status == status_filter]

    return licenses


@router.post("", response_model=LicenseResponse, status_code=status.HTTP_201_CREATED)
def create_license(
    data: LicenseCreate,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    existing = license_service.get_duplicate(db, data.product_title, data.vendor_name)
    if existing:
        label = f"{data.product_title} — {data.vendor_name}" if data.vendor_name else data.product_title
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A license for '{label}' already exists.",
        )
    lic = license_service.create_license(db, data)
    return license_service.enrich(lic)


@router.put("/{license_id}", response_model=LicenseResponse)
def update_license(
    license_id: int,
    data: LicenseUpdate,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    try:
        lic = license_service.update_license(db, license_id, data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if not lic:
        raise HTTPException(status_code=404, detail="License not found")
    return license_service.enrich(lic)


@router.delete("/{license_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_license(
    license_id: int,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    if not license_service.delete_license(db, license_id):
        raise HTTPException(status_code=404, detail="License not found")


@router.post("/bulk-delete")
def bulk_delete(
    data: LicenseBulkDeleteRequest,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    count = license_service.bulk_delete(db, data.ids)
    return {"deleted": count}


# ─── NDA Agreement (PDF) ──────────────────────────────────────────────────────

@router.post("/{license_id}/nda-document", response_model=LicenseResponse)
async def upload_nda_document(
    license_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    lic = license_service.get_by_id(db, license_id)
    if not lic:
        raise HTTPException(status_code=404, detail="License not found")

    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed for NDA agreements")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    lic = license_service.save_nda_document(db, lic, filename, contents)
    return license_service.enrich(lic)


@router.get("/{license_id}/nda-document")
def get_nda_document(
    license_id: int,
    download: bool = Query(False, description="true = force download, false = view inline"),
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    lic = license_service.get_by_id(db, license_id)
    if not lic:
        raise HTTPException(status_code=404, detail="License not found")

    path = license_service.get_nda_document_path(lic)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="No NDA agreement uploaded for this license")

    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=lic.nda_document_filename,
        content_disposition_type="attachment" if download else "inline",
    )


@router.delete("/{license_id}/nda-document", response_model=LicenseResponse)
def delete_nda_document(
    license_id: int,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_user),
):
    lic = license_service.get_by_id(db, license_id)
    if not lic:
        raise HTTPException(status_code=404, detail="License not found")

    lic = license_service.remove_nda_document(db, lic)
    return license_service.enrich(lic)
