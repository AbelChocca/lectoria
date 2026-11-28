# Lectoria

**AlpaCrew · Build with Gemini UPC 2026**

Lectoria ayuda a docentes a convertir evidencias dispersas de lectoescritura en actividades revisables. Acepta texto, JPG/PNG y MP3; Gemini extrae observaciones sustentadas en la evidencia; el docente las confirma o corrige; un agente consulta investigación científica en PostgreSQL/pgvector y genera una ficha PDF A4. La ficha completada puede volver como imagen para crear una evaluación de seguimiento vinculada a la anterior. El MVP no emite diagnósticos ni probabilidades clínicas.

## Arquitectura

`frontend/` es responsabilidad del equipo frontend. `backend/` contiene FastAPI, Pydantic v2, SQLAlchemy 2, LangChain `create_agent`, Gemini, ReportLab y PyMuPDF. PostgreSQL 16 con pgvector corre en Docker. El corpus científico curado está en `backend/data/knowledge/`; las evidencias y PDFs privados se guardan fuera de Git. `docs/` conserva los contratos compartidos. Los tests usan fakes y no llaman a Gemini ni PostgreSQL.

Flujo: **evidencia multimodal → hallazgos → confirmación docente → agente + RAG → PDF → imagen completada → nuevo assessment**.

## Arranque mínimo

```bash
docker compose up -d db
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/001_assessments.sql
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/002_pedagogical_worksheets.sql
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/003_worksheet_ownership.sql
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/004_assessment_followup.sql
cd backend
uv sync
uv run uvicorn lectoria.main:app --reload --log-level info
```

Configura `backend/.env` desde `backend/.env.example` con `GOOGLE_API_KEY` y `DATABASE_URL` para las operaciones reales; no publiques ese archivo. La API está en `http://127.0.0.1:8000/docs`. Para una base ya existente, aplica solo las migraciones pendientes. El corpus debe haberse ingerido previamente con `uv run python scripts/ingest_knowledge.py`; la ingesta consume cuota de embeddings. [Guía RAG](backend/docs/scientific-rag.md).

## Endpoints de la demo

| Operación | Ruta |
| --- | --- |
| Salud | `GET /api/v1/health` |
| Crear evaluación multimodal | `POST /api/v1/assessments` |
| Leer evaluación y hallazgos | `GET /api/v1/assessments/{id}` |
| Confirmar o corregir hallazgos | `POST /api/v1/assessments/{id}/confirm` |
| Generar ficha | `POST /api/v1/assessments/{id}/worksheet` |
| Descargar PDF | `GET /api/v1/worksheets/{id}/download` |
| Subir JPG/PNG completado | `POST /api/v1/worksheets/{id}/submissions` |

## Demo con datos ficticios

Con el assessment confirmado de la demo, en otra terminal desde `backend/`:

```bash
ASSESSMENT_ID=85bff063-8212-4cc5-815f-02e4d6b7b5d3
curl -sS "http://127.0.0.1:8000/api/v1/assessments/$ASSESSMENT_ID" | jq '{id,status,findings}'
curl -fsS -X POST "http://127.0.0.1:8000/api/v1/assessments/$ASSESSMENT_ID/worksheet" > /tmp/lectoria-worksheet.json
WORKSHEET_ID=$(jq -r .id /tmp/lectoria-worksheet.json)
curl -fsS "http://127.0.0.1:8000/api/v1/worksheets/$WORKSHEET_ID/download" -o /tmp/lectoria-ficha.pdf
uv run python -c 'import pymupdf; d=pymupdf.open("/tmp/lectoria-ficha.pdf"); print(d.page_count, "páginas; A4:", all(round(p.rect.width)==595 and round(p.rect.height)==842 for p in d))'
```

Imprime la ficha, completa una respuesta ficticia y guarda una foto JPG/PNG como `/tmp/lectoria-ficha-completada.png`. Luego:

```bash
curl -fsS -X POST "http://127.0.0.1:8000/api/v1/worksheets/$WORKSHEET_ID/submissions" \
  -F 'file=@/tmp/lectoria-ficha-completada.png;type=image/png' \
  -F 'teacher_observations=Ejemplo ficticio: revisó la escritura con apoyo docente' \
  > /tmp/lectoria-followup.json
jq '{id,parent_assessment_id,status,findings}' /tmp/lectoria-followup.json
```

El nuevo assessment queda en `awaiting_confirmation`. Revisa sus hallazgos y envía una decisión por cada índice a `/confirm`; después puedes llamar a `/worksheet` con su nuevo ID. Si no hay hallazgos verificables, el flujo se detiene sin fabricar una ficha. Los pasos detallados están en [la guía P3/P4](backend/docs/pedagogical-worksheets.md). Valida el backend con `cd backend && uv run ruff check . && uv run pytest`.
