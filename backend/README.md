# Backend Lectoria

Primero, desde la raíz del monorepo, inicia la base local:

```bash
docker compose up -d db
```

Después, desde `backend/`:

```bash
uv sync
test -f .env || cp .env.example .env
uv run uvicorn lectoria.main:app --reload
```

API: `http://127.0.0.1:8000/api/v1/health`  
OpenAPI interactivo: `http://127.0.0.1:8000/docs`

PostgreSQL se configura con `PASITO_DATABASE_URL` (también se acepta `DATABASE_URL`) y por defecto apunta al contenedor local. La API no exige una base para arrancar. El vector store crea sus tablas al iniciar la ingesta real; los modelos de negocio aún requieren migraciones propias.

Validación local: `uv run ruff check .` y `uv run pytest`.

Fichas pedagógicas P3: [confirmación, migración y prueba manual](docs/pedagogical-worksheets.md).

La ingesta científica y la búsqueda de prueba se describen en [docs/scientific-rag.md](docs/scientific-rag.md).
El procesamiento P2 y sus comandos manuales están en [docs/evidence-processing.md](docs/evidence-processing.md).

