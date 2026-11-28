# Backend Pasito

Primero, desde la raíz del monorepo, inicia la base local:

```bash
docker compose up -d db
```

Después, desde `backend/`:

```bash
uv sync
cp .env.example .env
uv run uvicorn pasito.main:app --reload
```

API: `http://127.0.0.1:8000/api/v1/health`  
OpenAPI interactivo: `http://127.0.0.1:8000/docs`

PostgreSQL se configura con `PASITO_DATABASE_URL` y por defecto apunta al contenedor local. P0 define el motor y los modelos; no crea tablas automáticamente ni exige una base para arrancar. Las migraciones y la ingesta corresponden a fases posteriores.

Validación local: `uv run ruff check .` y `uv run pytest`.

