from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    SECRET_KEY: str = "68d4f5077a26d1115a037c9454b20ceb315d36868081c62733b762a1801622ca"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    ADMIN_USERNAME: str = "levi"
    ADMIN_PASSWORD: str = "1542"

    DATABASE_URL: str = "sqlite:///./domain_tracker.db"

    # Directory where uploaded NDA agreement PDFs are stored (organised in
    # one sub-folder per service, using the original filename).
    UPLOAD_DIR: str = "./data/nda_documents"

    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: Optional[str] = None
    RECIPIENTS: Optional[str] = None

    class Config:
        env_file = ".env"
        extra = "allow"


settings = Settings()
