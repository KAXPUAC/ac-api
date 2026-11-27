import json
import logging
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError

from app import main as main_module
from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.core.security import CognitoJWTVerifier


def test_settings_parses_csv_and_json_collections() -> None:
    settings = Settings(
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
        CORS_ORIGINS="http://localhost:4200, https://amistadcristiana.gt",  # type: ignore[arg-type]
        COGNITO_USER_POOL_ID="us-east-1_TestPool",
        COGNITO_ALLOWED_CLIENT_IDS='["client_a", "client_b"]',  # type: ignore[arg-type]
        S3_PUBLIC_BUCKET="pub",
        S3_PRIVATE_BUCKET="priv",
        CLOUDFRONT_PUBLIC_DOMAIN="https://cdn.example.com",
        CLOUDFRONT_PRIVATE_DOMAIN="https://media.example.com",
    )

    assert settings.CORS_ORIGINS == ["http://localhost:4200", "https://amistadcristiana.gt"]
    assert settings.COGNITO_ALLOWED_CLIENT_IDS == {"client_a", "client_b"}


def test_json_formatter_outputs_valid_json() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Mensaje de prueba %s",
        args=("ok",),
        exc_info=None,
    )
    rendered = formatter.format(record)
    parsed = json.loads(rendered)

    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "app.test"
    assert parsed["message"] == "Mensaje de prueba ok"
    assert "timestamp" in parsed


async def test_health_check_returns_200_when_db_reachable(
    async_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_session = AsyncMock()
    mock_session.execute = AsyncMock(return_value=MagicMock())
    mock_context = AsyncMock()
    mock_context.__aenter__.return_value = mock_session
    mock_context.__aexit__.return_value = None

    monkeypatch.setattr(main_module, "AsyncSessionLocal", lambda: mock_context)

    response = await async_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "reachable"}


async def test_health_check_returns_503_when_db_unreachable(
    async_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_session = AsyncMock()
    mock_session.execute = AsyncMock(
        side_effect=OperationalError("SELECT 1", {}, Exception("connection refused"))
    )
    mock_context = AsyncMock()
    mock_context.__aenter__.return_value = mock_session
    mock_context.__aexit__.return_value = None

    monkeypatch.setattr(main_module, "AsyncSessionLocal", lambda: mock_context)

    response = await async_client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unreachable"}


async def test_cognito_verifier_rejects_missing_kid(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verifier = CognitoJWTVerifier(test_settings)
    monkeypatch.setattr(
        "app.core.security.jwt.get_unverified_header",
        lambda _token: {"alg": "RS256"},
    )

    with pytest.raises(HTTPException) as exc_info:
        await verifier.verify_access_token("fake.jwt.token")

    assert exc_info.value.status_code == 401


async def test_cognito_verifier_rejects_non_access_token(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verifier = CognitoJWTVerifier(test_settings)
    monkeypatch.setattr(
        "app.core.security.jwt.get_unverified_header",
        lambda _token: {"kid": "key-1"},
    )
    monkeypatch.setattr(
        verifier,
        "_get_jwks",
        AsyncMock(return_value={"keys": [{"kid": "key-1"}]}),
    )
    monkeypatch.setattr(
        "app.core.security.jwt.decode",
        lambda *_args, **_kwargs: {
            "token_use": "id",
            "client_id": "web_client",
            "sub": "user-123",
        },
    )

    with pytest.raises(HTTPException) as exc_info:
        await verifier.verify_access_token("fake.jwt.token")

    assert exc_info.value.status_code == 401


async def test_cognito_verifier_accepts_valid_access_token(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verifier = CognitoJWTVerifier(test_settings)
    monkeypatch.setattr(
        "app.core.security.jwt.get_unverified_header",
        lambda _token: {"kid": "key-1"},
    )
    monkeypatch.setattr(
        verifier,
        "_get_jwks",
        AsyncMock(return_value={"keys": [{"kid": "key-1"}]}),
    )
    monkeypatch.setattr(
        "app.core.security.jwt.decode",
        lambda *_args, **_kwargs: {
            "token_use": "access",
            "client_id": "web_client",
            "sub": "sub-abc",
            "username": "lider.sede",
            "scope": "openid email",
        },
    )

    principal = await verifier.verify_access_token("valid.jwt.token")
    assert principal.cognito_sub == "sub-abc"
    assert principal.username == "lider.sede"
    assert principal.client_id == "web_client"
    assert principal.scopes == ["openid", "email"]


async def test_cognito_verifier_returns_503_when_jwks_unavailable(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verifier = CognitoJWTVerifier(test_settings)

    class FailingClient:
        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> FailingClient:
            return self

        async def __aexit__(self, *_args: Any) -> None:
            return None

        async def get(self, _url: str) -> Any:
            raise httpx.ConnectError("network down")

    monkeypatch.setattr("app.core.security.httpx.AsyncClient", FailingClient)

    with pytest.raises(HTTPException) as exc_info:
        await verifier._get_jwks(force_refresh=True)

    assert exc_info.value.status_code == 503
