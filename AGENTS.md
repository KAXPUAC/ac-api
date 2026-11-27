# AGENTS.md — `amistad-cristiana-api`

Instrucciones operativas y estándares de ingeniería para agentes de IA y desarrolladores que trabajan en el backend de **Iglesia Amistad Cristiana** ("Pastoreando la Grey de Dios" — Guatemala).

## 1\. Stack Técnico Obligatorio

* **Lenguaje:** Python 3.14+ (prohibido TypeScript/Node.js en el backend).  
* **Framework Web:** FastAPI \+ Pydantic v2.  
* **Gestor de Proyecto y Paquetes:** `uv` (`pyproject.toml` \+ `uv.lock`). Prohibido usar `pip install` directo o `requirements.txt` manual.  
* **Base de Datos:** Amazon RDS PostgreSQL 16 \+ SQLAlchemy 2.0 (`asyncpg`) \+ migraciones con Alembic.  
* **Autenticación:** AWS Cognito User Pools (federación Google, Microsoft Entra ID y Sign in with Apple). Validación criptográfica RS256 contra el endpoint JWKS de Cognito.  
* **Almacenamiento y CDN:** Amazon S3 (bucket público vía CloudFront OAC; bucket privado con Presigned PUT URLs y CloudFront Signed URLs).

## 2\. Comandos de Trabajo (`uv`)

```sh
uv sync --dev
uv run fastapi dev app/main.py
uv run alembic upgrade head
uv run pytest
uv run ruff check .
uv run mypy app
```

## 3\. Reglas Estrictas de Código

1. **Indentación:** 4 espacios en todos los archivos (`.py`, `.yml`, `.json`, `.sql`, `.toml`). Prohibido usar tabulaciones o 2 espacios.  
2. **Tipado estricto:** Todas las funciones, métodos y dependencias FastAPI deben llevar anotaciones de tipo completas (`mypy` limpio).  
3. **Manejo explícito de errores:**  
   * Nunca omitir bloques `try/except` en llamadas a AWS (`boto3`), HTTP externo (JWKS Cognito) o transacciones de base de datos.  
   * Usar códigos HTTP semánticos (`401`, `403`, `404`, `409`, `422`, `503`) y logging estructurado en JSON sin exponer stack traces ni secretos al cliente.  
4. **Seguridad y Rendimiento:**  
   * Prohibida la concatenación de strings en SQL; usar exclusivamente consultas parametrizadas de SQLAlchemy.  
   * Evitar problemas N+1 cargando relaciones explícitamente con `selectinload` o `joinedload`.  
   * Validar todo endpoint administrativo contra los roles por sede (`user_campus_roles`) del usuario autenticado (`Zero Trust` por sede).  
   * Sanitizar URLs de redes sociales (YouTube, Facebook, Instagram) contra lista blanca de dominios; nunca aceptar HTML crudo (`<iframe>`).

## 4\. Estructura del Proyecto

```
amistad-cristiana-api/
├── AGENTS.md
├── README.md
├── .env.example
├── .gitignore
├── Dockerfile
├── pyproject.toml
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   ├── aws.py
│   │   └── logging.py
│   ├── db/
│   │   ├── base.py
│   │   └── session.py
│   └── modules/
│       ├── campuses/
│       ├── events/
│       ├── media_embeds/
│       ├── songbook/
│       └── users/
└── tests/
    └── conftest.py
```

## 5\. Orden de Ejecución Sugerido para el Agente

1. Inicializar entorno con `uv init --python 3.14` y agregar dependencias definidas en `README.md`.  
2. Implementar `app/core/config.py`, `app/core/security.py` (verificador JWKS de Cognito) y `app/db/session.py`.  
3. Crear modelos SQLAlchemy y migración inicial Alembic (`campuses`, `service_schedules`, `events`, `social_embeds`, `users`, `user_campus_roles`, `songs`, `song_sheets`, `song_rehearsal_videos`, `setlists`).  
4. Implementar routers públicos `/api/v1/public/*` y administrativos `/api/v1/admin/*` con pruebas en `pytest`.