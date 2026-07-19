import os
import warnings
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    secret_key: str = "colposcreen-development-secret-change-me"
    algorithm: str = "HS256"
    access_token_minutes: int = 480
    database_path: str = str(Path(__file__).resolve().parent.parent / "runtime" / "colposcreen.db")
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173", "http://127.0.0.1:5174")
    admin_password: str = "123456"
    doctor_password: str = "123456"
    rotate_seed_passwords: bool = False
    load_model_on_startup: bool = True


def _split_origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())


def _environment_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def get_settings() -> AppSettings:
    settings = AppSettings(
        secret_key=os.getenv("COLPOSCREEN_SECRET_KEY", AppSettings.secret_key),
        algorithm=os.getenv("COLPOSCREEN_JWT_ALGORITHM", AppSettings.algorithm),
        access_token_minutes=int(os.getenv("COLPOSCREEN_ACCESS_TOKEN_MINUTES", AppSettings.access_token_minutes)),
        database_path=os.getenv("COLPOSCREEN_DATABASE_PATH", AppSettings.database_path),
        cors_origins=_split_origins(os.getenv("COLPOSCREEN_CORS_ORIGINS", ",".join(AppSettings.cors_origins))),
        admin_password=os.getenv("COLPOSCREEN_ADMIN_PASSWORD", AppSettings.admin_password),
        doctor_password=os.getenv("COLPOSCREEN_DOCTOR_PASSWORD", AppSettings.doctor_password),
        rotate_seed_passwords=_environment_bool(
            "COLPOSCREEN_ROTATE_SEED_PASSWORDS", AppSettings.rotate_seed_passwords
        ),
        load_model_on_startup=_environment_bool(
            "COLPOSCREEN_LOAD_MODEL_ON_STARTUP", AppSettings.load_model_on_startup
        ),
    )
    if settings.secret_key == AppSettings.secret_key:
        warnings.warn(
            "The default development JWT secret is active; set COLPOSCREEN_SECRET_KEY before production deployment.",
            RuntimeWarning,
            stacklevel=2,
        )
    if settings.admin_password == AppSettings.admin_password or settings.doctor_password == AppSettings.doctor_password:
        warnings.warn(
            "Default development seed passwords are active; set COLPOSCREEN_ADMIN_PASSWORD and "
            "COLPOSCREEN_DOCTOR_PASSWORD before production deployment.",
            RuntimeWarning,
            stacklevel=2,
        )
    return settings
