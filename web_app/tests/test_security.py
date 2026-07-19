from datetime import timedelta

import pytest
from jose import JWTError

from app_config import AppSettings, get_settings
from security import create_access_token, decode_access_token, hash_password, verify_password


def test_hash_password_does_not_store_plaintext_and_verifies():
    password_hash = hash_password("123456")

    assert password_hash != "123456"
    assert verify_password("123456", password_hash) is True
    assert verify_password("wrong", password_hash) is False


def test_access_token_round_trips_user_claims():
    settings = AppSettings(secret_key="unit-test-secret", access_token_minutes=30)
    token = create_access_token(
        {"id": "user-admin", "username": "admin", "role": "admin"},
        settings=settings,
    )

    payload = decode_access_token(token, settings=settings)

    assert payload["sub"] == "user-admin"
    assert payload["username"] == "admin"
    assert payload["role"] == "admin"
    assert "exp" in payload


def test_access_token_rejects_wrong_secret():
    token = create_access_token(
        {"id": "user-admin", "username": "admin", "role": "admin"},
        settings=AppSettings(secret_key="first-secret"),
    )

    with pytest.raises(JWTError):
        decode_access_token(token, settings=AppSettings(secret_key="second-secret"))


def test_get_settings_warns_when_default_development_secret_is_active(monkeypatch):
    monkeypatch.delenv("COLPOSCREEN_SECRET_KEY", raising=False)

    with pytest.warns(RuntimeWarning, match="development JWT secret"):
        settings = get_settings()

    assert settings.secret_key == AppSettings.secret_key
