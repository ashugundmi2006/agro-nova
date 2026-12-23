import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    """Application settings loaded from environment variables."""

    def __init__(self) -> None:
        self.device_api_key: str = os.getenv("DEVICE_API_KEY", "dev-robot-key-123")
        self.farmer_pin: str = os.getenv("FARMER_PIN", "1234")
        self.auth_secret: str = os.getenv("AUTH_SECRET", "dev-farmer-auth-secret-123")
        self.database_url: str = os.getenv("DATABASE_URL", "sqlite:///./agro_nova.db")
        self.upload_dir: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))


settings = Settings()
