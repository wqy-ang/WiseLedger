"""Load WiseLedger configuration from the project .env and process environment."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from os import environ
from pathlib import Path

from dotenv import dotenv_values

DEFAULT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class ConfigurationError(ValueError):
    """A required setting is missing or invalid."""


@dataclass(frozen=True, slots=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str = field(repr=False)
    cors_origins: tuple[str, ...]


def _read_cors_origins(file_values: Mapping[str, str | None]) -> tuple[str, ...]:
    raw = environ.get("CORS_ORIGINS", file_values.get("CORS_ORIGINS")) or ""
    return tuple(dict.fromkeys(origin.strip() for origin in raw.split(",") if origin.strip()))


def load_cors_origins(env_file: Path = DEFAULT_ENV_FILE) -> tuple[str, ...]:
    return _read_cors_origins(dotenv_values(env_file, interpolate=False, encoding="utf-8-sig"))


def load_settings(env_file: Path = DEFAULT_ENV_FILE) -> Settings:
    file_values = dotenv_values(env_file, interpolate=False, encoding="utf-8-sig")

    def required(name: str, *, strip: bool = True) -> str:
        value = environ.get(name, file_values.get(name))
        if value is None or not value.strip():
            raise ConfigurationError(f"Missing {name}. Set it in the project .env or the environment.")
        return value.strip() if strip else value

    raw_port = required("DB_PORT")
    try:
        port = int(raw_port)
    except ValueError:
        raise ConfigurationError("DB_PORT must be an integer from 1 to 65535.") from None
    if not 1 <= port <= 65535:
        raise ConfigurationError("DB_PORT must be an integer from 1 to 65535.")

    return Settings(
        db_host=required("DB_HOST"),
        db_port=port,
        db_name=required("DB_NAME"),
        db_user=required("DB_USER"),
        db_password=required("DB_PASSWORD", strip=False),
        cors_origins=_read_cors_origins(file_values),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
