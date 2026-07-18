from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from jose import jwt
from passlib.context import CryptContext

from app_config import AppSettings, get_settings


password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def create_access_token(user: Mapping[str, Any], settings: AppSettings | None = None) -> str:
    active_settings = settings or get_settings()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=active_settings.access_token_minutes)
    payload = {
        "sub": str(user["id"]),
        "username": str(user["username"]),
        "role": str(user["role"]),
        "exp": expires_at,
    }
    return jwt.encode(payload, active_settings.secret_key, algorithm=active_settings.algorithm)


def decode_access_token(token: str, settings: AppSettings | None = None) -> dict[str, Any]:
    active_settings = settings or get_settings()
    return jwt.decode(token, active_settings.secret_key, algorithms=[active_settings.algorithm])
