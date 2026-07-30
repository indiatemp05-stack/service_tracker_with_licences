from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, Text, Boolean, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


# Payment term choices for Licenses — kept as plain strings (SQLite-friendly),
# validated at the schema layer.
PAYMENT_TERMS = ["Monthly", "Quarterly", "Half Yearly", "Yearly"]
PAYMENT_TERM_MONTH_DIVISOR = {
    "Monthly": 1,
    "Quarterly": 3,
    "Half Yearly": 6,
    "Yearly": 12,
}


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Service(Base):
    """
    Central table — tracks any service (domain, SSL cert, software licence,
    NDA, vendor contract, etc.) that has an expiry date.

    Required fields  : service_name, entity_name, expiry_date
    Optional fields  : everything else
    """
    __tablename__ = "services"

    id               = Column(Integer, primary_key=True, index=True)

    # ── Required ───────────────────────────────────────────────────────────
    service_name     = Column(String(255), nullable=False, index=True)   # e.g. "Domain", "SSL", "NDA"
    entity_name      = Column(String(255), nullable=False, index=True)   # e.g. "example.com", "Vendor X"
    expiry_date      = Column(Date, nullable=False)

    # ── Optional ───────────────────────────────────────────────────────────
    location         = Column(String(255), nullable=True)                # datacenter / geography
    start_date       = Column(Date, nullable=True)
    status           = Column(String(100), nullable=True)                # user-supplied status label
    service_provider = Column(String(255), nullable=True)                # Cloudflare, GoDaddy, AWS…
    account_details  = Column(Text, nullable=True)                       # login / account ID notes
    contact_details  = Column(Text, nullable=True)                       # account manager, phone…
    nda_status       = Column(String(100), nullable=True)                # "Signed", "Pending", "N/A"
    nda_expire_date  = Column(Date, nullable=True)
    cost             = Column(Numeric(12, 2), nullable=True)             # annual / contract cost

    # Optional NDA agreement PDF — stored on disk under UPLOAD_DIR/<service_id>/<original filename>.
    # This column only stores the original filename; nullable/optional.
    nda_document_filename = Column(String(500), nullable=True)

    created_at       = Column(DateTime(timezone=True), server_default=func.now())
    updated_at       = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    email_logs = relationship("EmailLog", back_populates="service", cascade="all, delete-orphan")


class License(Base):
    """
    Tracks software / vendor licenses, expressed as a pool of seats that get
    assigned, expired, or remain available — with a renewal date instead of
    a single expiry date. Mirrors the Service model's architecture and reuses
    the same notification / NDA / CSV machinery.

    Required fields : product_title, total_licenses, expired_licenses,
                       assigned_licenses, purchase_date, renewal_date,
                       unit_cost, vendor_name
    Optional fields : payment_term, primary_contact, vendor_email,
                       vendor_phone (at least 2 of these 3 vendor-contact
                       fields are required — enforced at the schema layer)
    """
    __tablename__ = "licenses"

    id = Column(Integer, primary_key=True, index=True)

    # ── Required ───────────────────────────────────────────────────────────
    product_title      = Column(String(255), nullable=False, index=True)
    total_licenses     = Column(Integer, nullable=False)
    expired_licenses   = Column(Integer, nullable=False, default=0)
    assigned_licenses  = Column(Integer, nullable=False, default=0)
    purchase_date      = Column(Date, nullable=False)
    renewal_date        = Column(Date, nullable=False)

    # ── Optional (all remaining fields, including cost/vendor info, per spec) ──
    unit_cost            = Column(Numeric(12, 2), nullable=True)   # cost for the selected payment_term
    vendor_name          = Column(String(255), nullable=True)

    payment_term       = Column(String(50), nullable=True)          # Monthly | Quarterly | Half Yearly | Yearly
    primary_contact    = Column(String(255), nullable=True)
    vendor_email       = Column(String(255), nullable=True)
    vendor_phone       = Column(String(50), nullable=True)

    # Optional NDA agreement PDF — stored on disk under UPLOAD_DIR/licenses/<license_id>/<original filename>.
    nda_document_filename = Column(String(500), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    email_logs = relationship("EmailLog", back_populates="license", cascade="all, delete-orphan")


class EmailLog(Base):
    """
    Tracks every reminder email attempt, including both successful sends and
    failures.  Only successful sent emails are treated as completed reminders
    for duplicate-prevention.

    Shared between Services and Licenses: exactly one of service_id /
    license_id is populated, discriminated by item_type, so both modules
    reuse the exact same scheduler, table, and duplicate-prevention logic.
    """
    __tablename__ = "email_logs"

    id            = Column(Integer, primary_key=True, index=True)
    item_type     = Column(String(20), nullable=False, default="service")   # "service" | "license"
    service_id    = Column(Integer, ForeignKey("services.id", ondelete="CASCADE"), nullable=True)
    license_id    = Column(Integer, ForeignKey("licenses.id", ondelete="CASCADE"), nullable=True)
    email_type    = Column(String(50), nullable=False)   # "expiry_60d" | "expiry_30d" | "expiry_7d" | "expiry_1d"
    days_before   = Column(Integer, nullable=False)       # 60 | 30 | 7 | 1
    recipient     = Column(String(255), nullable=False)
    status        = Column(String(50), nullable=False, default="sent")
    error_message = Column(Text, nullable=True)
    sent_at       = Column(DateTime(timezone=True), server_default=func.now())

    service = relationship("Service", back_populates="email_logs")
    license = relationship("License", back_populates="email_logs")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id          = Column(Integer, primary_key=True, index=True)
    action      = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())


class AppSettings(Base):
    __tablename__ = "app_settings"

    id                = Column(Integer, primary_key=True, index=True)
    smtp_host         = Column(String(255), nullable=True)
    smtp_port         = Column(Integer, default=587)
    smtp_username     = Column(String(255), nullable=True)
    smtp_password     = Column(String(255), nullable=True)
    smtp_from         = Column(String(255), nullable=True)
    recipients        = Column(Text, nullable=True)         # comma-separated
    scheduler_enabled = Column(Boolean, default=True)
    updated_at        = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
