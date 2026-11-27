import os
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db",
)
os.environ.setdefault("COGNITO_USER_POOL_ID", "us-east-1_TestPool123")
os.environ.setdefault("COGNITO_ALLOWED_CLIENT_IDS", '["web_client","mobile_client"]')
os.environ.setdefault("S3_PUBLIC_BUCKET", "test-public-bucket")
os.environ.setdefault("S3_PRIVATE_BUCKET", "test-private-bucket")
os.environ.setdefault("CLOUDFRONT_PUBLIC_DOMAIN", "https://cdn.example.com")
os.environ.setdefault("CLOUDFRONT_PRIVATE_DOMAIN", "https://media.example.com")

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        DATABASE_URL="postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db",
        AWS_REGION="us-east-1",
        COGNITO_USER_POOL_ID="us-east-1_TestPool123",
        COGNITO_ALLOWED_CLIENT_IDS={"web_client", "mobile_client"},
        S3_PUBLIC_BUCKET="test-public-bucket",
        S3_PRIVATE_BUCKET="test-private-bucket",
        CLOUDFRONT_PUBLIC_DOMAIN="https://cdn.example.com",
        CLOUDFRONT_PRIVATE_DOMAIN="https://media.example.com",
    )


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient]:
    application = create_app()
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
