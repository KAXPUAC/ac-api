# amistad-cristiana-api

Backend API-First para **Iglesia Amistad Cristiana** (*Pastoreando la Grey de Dios* — Guatemala).

## Inicialización Rápida (`uv`)

```bash
uv init --python 3.14 --no-workspace
uv add "fastapi[standard]" "sqlalchemy[asyncio]" asyncpg alembic pydantic-settings "python-jose[cryptography]" httpx boto3
uv add --dev pytest pytest-asyncio ruff mypy
cp .env.example .env
uv run alembic upgrade head
uv run fastapi dev app/main.py
```

## Documentación OpenAPI

Con el servidor levantado en local:
* Swagger UI: `http://localhost:8000/docs`
* Esquema OpenAPI JSON (consumido por Angular y Flutter): `http://localhost:8000/openapi.json`