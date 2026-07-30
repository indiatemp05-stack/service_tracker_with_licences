from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from contextlib import asynccontextmanager
from sqlalchemy import inspect, text
import logging

from app.core.database import engine, SessionLocal
from app.core.config import settings
from app.core.security import hash_password
from app.models.models import Base, User, AppSettings
from app.api import auth, domains, licenses
from app.api.app_routes import router as app_router
from app.services.email_service import run_reminder_check

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def sync_env_settings_to_db(db):
    row = db.query(AppSettings).first()
    if not row:
        return

    changed = False
    mapping = {
        "smtp_host":     settings.SMTP_HOST,
        "smtp_port":     settings.SMTP_PORT,
        "smtp_username": settings.SMTP_USERNAME,
        "smtp_password": settings.SMTP_PASSWORD,
        "smtp_from":     settings.SMTP_FROM,
        "recipients":    settings.RECIPIENTS,
    }

    for field, env_value in mapping.items():
        if env_value is None:
            continue
        current = getattr(row, field)
        if field == "smtp_port":
            if current != env_value:
                setattr(row, field, env_value)
                changed = True
        elif str(current or "") != str(env_value).strip():
            setattr(row, field, str(env_value).strip())
            changed = True

    if changed:
        db.commit()
        logger.info("AppSettings updated from environment variables.")


def run_lightweight_migrations():
    """
    Base.metadata.create_all only creates missing tables — it does not add
    new columns to tables that already exist. This adds any columns that
    were introduced after the initial release, so existing databases (with
    existing data) upgrade in place instead of needing a manual migration.
    """
    inspector = inspect(engine)
    if "services" not in inspector.get_table_names():
        return

    existing_columns = {c["name"] for c in inspector.get_columns("services")}
    if "nda_document_filename" not in existing_columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE services ADD COLUMN nda_document_filename VARCHAR(500)"))
        logger.info("Migrated: added 'nda_document_filename' column to services table.")

    # email_logs is shared between Services and Licenses (see models.py). Existing
    # databases have service_id as NOT NULL with no item_type/license_id columns —
    # SQLite can't ALTER a column's nullability in place, so rebuild the table.
    if "email_logs" in inspector.get_table_names():
        email_log_columns = {c["name"] for c in inspector.get_columns("email_logs")}
        if "item_type" not in email_log_columns or "license_id" not in email_log_columns:
            with engine.begin() as conn:
                conn.execute(text("""
                    CREATE TABLE email_logs_new (
                        id INTEGER PRIMARY KEY,
                        item_type VARCHAR(20) NOT NULL DEFAULT 'service',
                        service_id INTEGER,
                        license_id INTEGER,
                        email_type VARCHAR(50) NOT NULL,
                        days_before INTEGER NOT NULL,
                        recipient VARCHAR(255) NOT NULL,
                        status VARCHAR(50) NOT NULL DEFAULT 'sent',
                        error_message TEXT,
                        sent_at DATETIME,
                        FOREIGN KEY(service_id) REFERENCES services(id) ON DELETE CASCADE,
                        FOREIGN KEY(license_id) REFERENCES licenses(id) ON DELETE CASCADE
                    )
                """))
                conn.execute(text("""
                    INSERT INTO email_logs_new
                        (id, item_type, service_id, license_id, email_type, days_before, recipient, status, error_message, sent_at)
                    SELECT id, 'service', service_id, NULL, email_type, days_before, recipient, status, error_message, sent_at
                    FROM email_logs
                """))
                conn.execute(text("DROP TABLE email_logs"))
                conn.execute(text("ALTER TABLE email_logs_new RENAME TO email_logs"))
            logger.info("Migrated: email_logs table rebuilt with 'item_type'/'license_id' columns for License reminder support.")

    # Unit Cost and Vendor Name were originally required on Licenses; they are
    # now optional. SQLite can't drop a NOT NULL constraint in place, so
    # rebuild the table in-place, preserving every existing row, whenever an
    # earlier deployment created it with the old (stricter) schema.
    if "licenses" in inspector.get_table_names():
        license_columns = {c["name"]: c for c in inspector.get_columns("licenses")}
        needs_rebuild = (
            license_columns.get("unit_cost", {}).get("nullable") is False
            or license_columns.get("vendor_name", {}).get("nullable") is False
        )
        if needs_rebuild:
            with engine.begin() as conn:
                conn.execute(text("""
                    CREATE TABLE licenses_new (
                        id INTEGER PRIMARY KEY,
                        product_title VARCHAR(255) NOT NULL,
                        total_licenses INTEGER NOT NULL,
                        expired_licenses INTEGER NOT NULL DEFAULT 0,
                        assigned_licenses INTEGER NOT NULL DEFAULT 0,
                        purchase_date DATE NOT NULL,
                        renewal_date DATE NOT NULL,
                        unit_cost NUMERIC(12, 2),
                        vendor_name VARCHAR(255),
                        payment_term VARCHAR(50),
                        primary_contact VARCHAR(255),
                        vendor_email VARCHAR(255),
                        vendor_phone VARCHAR(50),
                        nda_document_filename VARCHAR(500),
                        created_at DATETIME,
                        updated_at DATETIME
                    )
                """))
                conn.execute(text("""
                    INSERT INTO licenses_new
                        (id, product_title, total_licenses, expired_licenses, assigned_licenses,
                         purchase_date, renewal_date, unit_cost, vendor_name, payment_term,
                         primary_contact, vendor_email, vendor_phone, nda_document_filename, created_at, updated_at)
                    SELECT id, product_title, total_licenses, expired_licenses, assigned_licenses,
                           purchase_date, renewal_date, unit_cost, vendor_name, payment_term,
                           primary_contact, vendor_email, vendor_phone, nda_document_filename, created_at, updated_at
                    FROM licenses
                """))
                conn.execute(text("DROP TABLE licenses"))
                conn.execute(text("ALTER TABLE licenses_new RENAME TO licenses"))
            logger.info("Migrated: licenses table rebuilt with optional Unit Cost / Vendor Name columns.")


def init_db():
    Base.metadata.create_all(bind=engine)
    run_lightweight_migrations()
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == settings.ADMIN_USERNAME).first():
            db.add(User(
                username        = settings.ADMIN_USERNAME,
                hashed_password = hash_password(settings.ADMIN_PASSWORD),
            ))
            db.commit()
            logger.info(f"Admin user '{settings.ADMIN_USERNAME}' created.")

        if not db.query(AppSettings).first():
            db.add(AppSettings())
            db.commit()
            logger.info("Default settings row created.")

        sync_env_settings_to_db(db)
    finally:
        db.close()


def run_scheduler_job():
    db = SessionLocal()
    try:
        run_reminder_check(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        run_scheduler_job,
        CronTrigger(hour=18, minute=55),
        id="daily_reminder",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("APScheduler started — daily reminder check at 12:50.")
    yield
    scheduler.shutdown()
    logger.info("APScheduler stopped.")


app = FastAPI(title="Service Tracker API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(domains.router)   # mounted at /services
app.include_router(licenses.router)  # mounted at /licenses
app.include_router(app_router)


# Pydantic/FastAPI's default 422 body is a raw list of {loc, msg, type} objects.
# Flatten it into a single, precise, human-readable string — e.g.
# "Renewal Date: Field required; Unit Cost: Unit Cost cannot be negative." —
# so the frontend can show the *exact* backend validation reason rather than
# a generic "Failed to save" message, and multiple errors are shown together.
FIELD_LABELS = {
    "product_title": "Product Title", "total_licenses": "Total Licenses",
    "expired_licenses": "Expired Licenses", "assigned_licenses": "Assigned Licenses",
    "purchase_date": "Purchase Date", "renewal_date": "Renewal Date",
    "unit_cost": "Unit Cost", "vendor_name": "Vendor Name",
    "payment_term": "Payment Term", "primary_contact": "Primary Contact",
    "vendor_email": "Vendor Email", "vendor_phone": "Vendor Phone",
    "service_name": "Service Name", "entity_name": "Entity Name",
    "expiry_date": "Expiration Date",
}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    messages = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
        field = loc[-1] if loc else None
        label = FIELD_LABELS.get(field, field.replace("_", " ").title() if field else None)
        msg = err.get("msg", "Invalid value")
        # Pydantic v2 prefixes custom ValueError messages with "Value error, " — strip that noise.
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        if msg == "Field required":
            msg = f"{label} is required." if label else "This field is required."
        elif label and not msg.lower().startswith(label.lower()):
            msg = f"{label}: {msg}"
        messages.append(msg)

    detail = " ".join(messages) if messages else "Invalid request."
    return JSONResponse(status_code=422, content={"detail": detail, "errors": messages})


@app.get("/health")
def health():
    return {"status": "ok"}
