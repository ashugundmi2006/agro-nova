import hmac
from fastapi import Header, HTTPException, status

from app.config import settings


def require_device_api_key(x_api_key: str | None = Header(default=None)) -> str:
    """Validate the robot device API key passed in the X-API-Key header."""
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.device_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing device API key",
        )
    return x_api_key
