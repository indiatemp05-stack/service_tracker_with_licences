from pydantic import BaseModel, field_validator, model_validator
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

PAYMENT_TERMS = ["Monthly", "Quarterly", "Half Yearly", "Yearly"]


# ─── Auth ────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


# ─── Service ─────────────────────────────────────────────────────────────────

class ServiceBase(BaseModel):
    # Required
    service_name:     str
    entity_name:      str
    expiry_date:      date

    # Optional
    location:         Optional[str]     = None
    start_date:       Optional[date]    = None
    status:           Optional[str]     = None   # user-supplied label (separate from computed expiry status)
    service_provider: Optional[str]     = None
    account_details:  Optional[str]     = None
    contact_details:  Optional[str]     = None
    nda_status:       Optional[str]     = None
    nda_expire_date:  Optional[date]    = None
    cost:             Optional[Decimal] = None


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    """All fields optional — only supplied fields are updated (PATCH semantics)."""
    service_name:     Optional[str]     = None
    entity_name:      Optional[str]     = None
    expiry_date:      Optional[date]    = None
    location:         Optional[str]     = None
    start_date:       Optional[date]    = None
    status:           Optional[str]     = None
    service_provider: Optional[str]     = None
    account_details:  Optional[str]     = None
    contact_details:  Optional[str]     = None
    nda_status:       Optional[str]     = None
    nda_expire_date:  Optional[date]    = None
    cost:             Optional[Decimal] = None


class ServiceResponse(ServiceBase):
    id:         int
    created_at: datetime
    updated_at: datetime

    # Optional NDA agreement PDF — managed via dedicated upload/download endpoints,
    # not through the regular create/update payload.
    nda_document_filename: Optional[str] = None

    # Computed by the service layer — never stored in DB
    expiry_status:     Optional[str] = None   # "healthy" | "expiring_soon" | "expired"
    days_remaining:    Optional[int] = None

    model_config = {"from_attributes": True}


class BulkDeleteRequest(BaseModel):
    ids: List[int]


class BulkUpdateRequest(BaseModel):
    ids:              List[int]
    service_provider: Optional[str] = None
    status:           Optional[str] = None


# ─── License ─────────────────────────────────────────────────────────────────
# Only Product Title, Total Licenses, Purchase Date, and Renewal Date are
# mandatory — everything else (including vendor details and NDA) is optional.
# Over-assignment (Assigned + Expired > Total) is a real-world scenario and is
# intentionally NOT blocked; Available Licenses is allowed to go negative and
# is surfaced as an "Over Assigned" status instead.

class LicenseBase(BaseModel):
    # Required
    product_title:     str
    total_licenses:    int
    purchase_date:     date
    renewal_date:      date

    # Optional
    expired_licenses:  Optional[int]     = 0
    assigned_licenses: Optional[int]     = 0
    unit_cost:         Optional[Decimal] = None
    vendor_name:       Optional[str]     = None
    payment_term:      Optional[str]     = None
    primary_contact:   Optional[str]     = None
    vendor_email:      Optional[str]     = None
    vendor_phone:      Optional[str]     = None

    @field_validator("product_title")
    @classmethod
    def _product_title_required(cls, v):
        if not v or not v.strip():
            raise ValueError("Product Title is required.")
        return v.strip()

    @field_validator("total_licenses")
    @classmethod
    def _total_non_negative(cls, v):
        if v is None:
            raise ValueError("Total Licenses is required.")
        if v < 0:
            raise ValueError("Total Licenses cannot be negative.")
        return v

    @field_validator("expired_licenses", "assigned_licenses")
    @classmethod
    def _non_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Value cannot be negative.")
        return v

    @field_validator("unit_cost")
    @classmethod
    def _cost_non_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Unit Cost cannot be negative.")
        return v

    @field_validator("payment_term")
    @classmethod
    def _valid_payment_term(cls, v):
        if v is not None and v != "" and v not in PAYMENT_TERMS:
            raise ValueError(f"Payment Term must be one of: {', '.join(PAYMENT_TERMS)}.")
        return v

    @model_validator(mode="after")
    def _validate_dates(self):
        if self.purchase_date and self.renewal_date and self.purchase_date > self.renewal_date:
            raise ValueError("Purchase Date cannot be after Renewal Date.")
        return self


class LicenseCreate(LicenseBase):
    pass


class LicenseUpdate(BaseModel):
    """All fields optional — only supplied fields are updated (PATCH semantics)."""
    product_title:     Optional[str]     = None
    total_licenses:    Optional[int]     = None
    expired_licenses:  Optional[int]     = None
    assigned_licenses: Optional[int]     = None
    purchase_date:     Optional[date]    = None
    renewal_date:      Optional[date]    = None
    unit_cost:         Optional[Decimal] = None
    vendor_name:       Optional[str]     = None
    payment_term:      Optional[str]     = None
    primary_contact:   Optional[str]     = None
    vendor_email:      Optional[str]     = None
    vendor_phone:      Optional[str]     = None

    @field_validator("product_title")
    @classmethod
    def _product_title_not_blank(cls, v):
        if v is not None and not v.strip():
            raise ValueError("Product Title cannot be blank.")
        return v.strip() if v is not None else v

    @field_validator("total_licenses")
    @classmethod
    def _total_non_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Total Licenses cannot be negative.")
        return v

    @field_validator("expired_licenses", "assigned_licenses")
    @classmethod
    def _non_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Value cannot be negative.")
        return v

    @field_validator("unit_cost")
    @classmethod
    def _cost_non_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("Unit Cost cannot be negative.")
        return v

    @field_validator("payment_term")
    @classmethod
    def _valid_payment_term(cls, v):
        if v is not None and v != "" and v not in PAYMENT_TERMS:
            raise ValueError(f"Payment Term must be one of: {', '.join(PAYMENT_TERMS)}.")
        return v


class LicenseResponse(LicenseBase):
    id:         int
    created_at: datetime
    updated_at: datetime

    nda_document_filename: Optional[str] = None

    # Computed by the service layer — never stored in DB
    available_licenses: Optional[int] = None   # can be negative when over-assigned
    monthly_unit_cost:  Optional[Decimal] = None
    expiry_status:      Optional[str] = None   # "healthy" | "expiring_soon" | "expired" | "over_assigned"
    days_remaining:     Optional[int] = None

    model_config = {"from_attributes": True}


class LicenseBulkDeleteRequest(BaseModel):
    ids: List[int]


class LicenseCSVPreviewRow(BaseModel):
    row:               int
    product_title:     str
    total_licenses:    Optional[str] = None
    expired_licenses:  Optional[str] = None
    assigned_licenses: Optional[str] = None
    purchase_date:     Optional[str] = None
    payment_term:      Optional[str] = None
    renewal_date:      Optional[str] = None
    unit_cost:         Optional[str] = None
    vendor_name:       Optional[str] = None
    primary_contact:   Optional[str] = None
    vendor_email:      Optional[str] = None
    vendor_phone:      Optional[str] = None
    is_duplicate:      bool = False
    is_valid:          bool = True
    error:             Optional[str] = None


# ─── Dashboard ───────────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total:            int
    healthy:          int
    expiring_soon:    int   # expiring within next 60 days
    expired:          int
    expiring_next_60: List[ServiceResponse]
    recently_expired: List[ServiceResponse]


class LicenseDashboardStats(BaseModel):
    total_products:        int
    total_licenses:        int
    total_assigned:        int
    total_available:       int
    overall_utilization:   float   # percentage
    expired_licenses:      int
    estimated_monthly_cost: Decimal
    expiring_soon:          int
    expired:                int
    over_assigned:          int     # count of products with Available Licenses < 0
    total_over_used_licenses: int   # sum of the absolute shortage across all over-assigned products
    expiring_next_60:       List[LicenseResponse]
    recently_expired:       List[LicenseResponse]


class CombinedDashboardStats(BaseModel):
    services: DashboardStats
    licenses: LicenseDashboardStats


# ─── Settings ────────────────────────────────────────────────────────────────

class SettingsUpdate(BaseModel):
    smtp_host:         Optional[str]  = None
    smtp_port:         Optional[int]  = 587
    smtp_username:     Optional[str]  = None
    smtp_password:     Optional[str]  = None
    smtp_from:         Optional[str]  = None
    recipients:        Optional[str]  = None
    scheduler_enabled: Optional[bool] = True


class SettingsResponse(BaseModel):
    smtp_host:         Optional[str]  = None
    smtp_port:         Optional[int]  = 587
    smtp_username:     Optional[str]  = None
    smtp_from:         Optional[str]  = None
    recipients:        Optional[str]  = None
    scheduler_enabled: Optional[bool] = True

    model_config = {"from_attributes": True}


# ─── Activity Log ────────────────────────────────────────────────────────────

class ActivityLogResponse(BaseModel):
    id:          int
    action:      str
    description: Optional[str] = None
    created_at:  datetime

    model_config = {"from_attributes": True}


# ─── Email Log ───────────────────────────────────────────────────────────────

class EmailLogResponse(BaseModel):
    id:           int
    item_type:    str = "service"
    service_id:   Optional[int] = None
    license_id:   Optional[int] = None
    email_type:   str
    days_before:  int
    recipient:    str
    status:       str
    error_message: Optional[str] = None
    sent_at:      datetime
    service_name: Optional[str] = None
    entity_name:  Optional[str] = None
    product_title: Optional[str] = None

    model_config = {"from_attributes": True}


# ─── CSV Import ──────────────────────────────────────────────────────────────

class CSVImportResult(BaseModel):
    imported: int
    updated:  int
    skipped:  int
    invalid:  int
    errors:   List[str] = []


class CSVPreviewRow(BaseModel):
    row:              int
    service_name:     str
    entity_name:      str
    expiry_date:      str
    location:         Optional[str] = None
    start_date:       Optional[str] = None
    status:           Optional[str] = None
    service_provider: Optional[str] = None
    account_details:  Optional[str] = None
    contact_details:  Optional[str] = None
    nda_status:       Optional[str] = None
    nda_expire_date:  Optional[str] = None
    cost:             Optional[str] = None
    is_duplicate:     bool = False
    is_valid:         bool = True
    error:            Optional[str] = None
