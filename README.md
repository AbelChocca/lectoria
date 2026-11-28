# Pasito

**AlpaCrew · Build with Gemini UPC 2026**

Pasito acompaña a docentes en el seguimiento de lectoescritura. El problema: las evidencias de aula llegan en varios formatos y cuesta convertir observaciones dispersas en actividades útiles y trazables. El MVP propone recibir texto, imágenes o audio; extraer observaciones; contrastarlas con fuentes científicas mediante RAG; y generar fichas PDF personalizadas con espacio para respuestas y notas docentes. Las fichas completadas vuelven al ciclo para observar avances. Pasito no emite diagnósticos médicos ni probabilidades clínicas de dislexia.

## Arquitectura y stack

Frontend independiente → API FastAPI `/api/v1` → casos de uso → PostgreSQL. Fases posteriores incorporarán Gemini con LangChain, búsqueda con pgvector y fichas con ReportLab/PyMuPDF. El backend usa Python 3.12, uv, Pydantic v2, SQLAlchemy 2, pytest y Ruff. P0 instala solo las dependencias que usa.

```text
backend/             API, contratos, persistencia y pruebas
frontend/            reservado para el equipo frontend
docs/                arquitectura, contrato y plan
.github/workflows/   validación del backend
```

## Ejecutar el backend

```bash
docker compose up -d db
cd backend
uv sync
cp .env.example .env
uv run uvicorn pasito.main:app --reload
```

Salud: `http://127.0.0.1:8000/api/v1/health` · Swagger: `http://127.0.0.1:8000/docs` · OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`.

PostgreSQL 16 con pgvector corre en Docker y guarda sus datos en el volumen `pasito_pg_data`. El puerto solo escucha en `127.0.0.1` y usa autenticación `trust` para desarrollo local; no uses este Compose fuera de tu equipo. Comprueba la extensión con `docker compose exec db psql -U pasito -d pasito -c '\dx vector'`. Para detenerla: `docker compose down` (el volumen se conserva).

El backend es responsabilidad del responsable de API e integraciones de IA. El equipo frontend desarrolla su aplicación en `frontend/` y consume los contratos de [docs/api-contract.md](docs/api-contract.md). P0 no necesita PostgreSQL activo para arrancar; las operaciones de datos llegarán en fases posteriores.

