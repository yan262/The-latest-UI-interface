import os
import warnings
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    secret_key: str = "colposcreen-development-secret-change-me"
    algorithm: str = "HS256"
    access_token_minutes: int = 480
    database_path: str = str(Path(__file__).with_name("colposcreen.db"))
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173", "http://127.0.0.1:5174")


def _split_origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())


def get_settings() -> AppSettings:
    settings = AppSettings(
        secret_key=os.getenv("COLPOSCREEN_SECRET_KEY", AppSettings.secret_key),
        algorithm=os.getenv("COLPOSCREEN_JWT_ALGORITHM", AppSettings.algorithm),
        access_token_minutes=int(os.getenv("COLPOSCREEN_ACCESS_TOKEN_MINUTES", AppSettings.access_token_minutes)),
        database_path=os.getenv("COLPOSCREEN_DATABASE_PATH", AppSettings.database_path),
        cors_origins=_split_origins(os.getenv("COLPOSCREEN_CORS_ORIGINS", ",".join(AppSettings.cors_origins))),
    )
    if settings.secret_key == AppSettings.secret_key:
        warnings.warn(
            "The default development JWT secret is active; set COLPOSCREEN_SECRET_KEY before production deployment.",
            RuntimeWarning,
            stacklevel=2,
        )
    return settings
