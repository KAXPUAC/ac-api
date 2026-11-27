import json
from functools import lru_cache
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "Iglesia Amistad Cristiana API"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:4200"]

    DATABASE_URL: str
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    AWS_REGION: str = "us-east-1"
    COGNITO_USER_POOL_ID: str
    COGNITO_ALLOWED_CLIENT_IDS: set[str]

    S3_PUBLIC_BUCKET: str
    S3_PRIVATE_BUCKET: str
    CLOUDFRONT_PUBLIC_DOMAIN: str
    CLOUDFRONT_PRIVATE_DOMAIN: str
    CLOUDFRONT_KEY_PAIR_ID: str = ""

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("CORS_ORIGINS debe ser una lista o cadena separada por comas.")

    @field_validator("COGNITO_ALLOWED_CLIENT_IDS", mode="before")
    @classmethod
    def _parse_client_ids(cls, value: Any) -> set[str]:
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                parsed = json.loads(raw)
                return {str(item).strip() for item in parsed if str(item).strip()}
            return {item.strip() for item in raw.split(",") if item.strip()}
        if isinstance(value, (set, list, tuple)):
            return {str(item).strip() for item in value if str(item).strip()}
        raise ValueError("COGNITO_ALLOWED_CLIENT_IDS debe contener al menos un client_id.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()