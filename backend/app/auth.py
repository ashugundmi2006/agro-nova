import base64
import hashlib
import hmac
import json
import time
from fastapi import Header, HTTPException, Query, status

from app.config import settings

TOKEN_TTL_SECONDS = 7 * 24 * 60 * 60  # 7 days


def require_device_api_key(x_api_key: str | None = Header(default=None)) -> str:
    """Validate the robot device API key passed in the X-API-Key header."""
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.device_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing device API key",
        )
    return x_api_key


def create_farmer_token() -> str:
    """Issue a signed HMAC bearer token for the authenticated farmer."""
    payload = {
        "role": "farmer",
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    encoded = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
    sig = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{encoded}.{sig}"


def verify_farmer_token(token: str) -> bool:
    """Verify HMAC signature and expiry of a farmer token."""
    try:
        encoded, sig = token.split(".", 1)
        expected_sig = hmac.new(
            settings.auth_secret.encode("utf-8"),
            encoded.encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return False
        payload = json.loads(base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8"))
        return payload.get("role") == "farmer" and int(payload.get("exp", 0)) > int(time.time())
    except Exception:
        return False


def require_farmer_auth(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> str:
    """Require a valid farmer bearer token via Authorization header or query param."""
    raw_token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    elif token:
        raw_token = token.strip()

    if not raw_token or not verify_farmer_token(raw_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Farmer sign-in required",
        )
    return raw_token
