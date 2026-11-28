# P2: procesamiento de evidencias

`POST /api/v1/assessments` recibe `multipart/form-data`: `student_id` (UUID), `text` (respuesta textual opcional), `files` (JPG, PNG o MP3; hasta cinco evidencias en total), `teacher_context` y `task_instructions` opcionales. `task_instructions` es la referencia aportada por el docente; nunca se presenta como texto extraído del estudiante. `GET /api/v1/assessments/{id}` devuelve el resultado persistido. La respuesta incluye `evidence[].extracted_content` con `instructions_text`, `response_text`, `unclassified_content`, confianza cualitativa, observaciones y advertencias; `findings` referencia los IDs de evidencia. Puede haber cero hallazgos. Todas las evaluaciones nuevas requieren revisión docente y quedan en `awaiting_confirmation`.

Los archivos se validan por extensión, MIME, tamaño y contenido decodificable; se guardan con nombres UUID en `PASITO_EVIDENCE_DIR`, ignorado por Git. La API no devuelve rutas internas. El análisis usa `ChatGoogleGenerativeAI` con salida Pydantic y una llamada por evidencia. No usa RAG, agente ni diagnóstico clínico. Los hallazgos sin fragmento literal de respuesta se omiten. Una comparación con palabras esperadas exige `comparison_to_reference=true` y `reference_excerpt` presente literalmente en `task_instructions`; una consigna genérica no autoriza inferir palabras esperadas. Las imágenes deben contener contenido lingüístico legible y los audios una respuesta audible para producir hallazgos.

## Preparación local

Desde la raíz, con Docker activo, aplica la migración explícita antes de iniciar la API:

```bash
docker compose up -d db
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U pasito -d pasito < backend/migrations/001_assessments.sql
docker compose exec db psql -U pasito -d pasito -c "INSERT INTO students (id, display_name, grade_level) VALUES ('11111111-1111-4111-8111-111111111111', 'Estudiante ficticio A', '2.º primaria') ON CONFLICT (id) DO NOTHING"
cd backend
uv sync
uv run uvicorn lectoria.main:app --reload
```

Conserva tu `.env` actual y su `GOOGLE_API_KEY`; no lo reemplaces. Los siguientes ejemplos llaman a Gemini y pueden consumir cuota. Usa únicamente material ficticio y una instancia local: P2 aún no incorpora autenticación.

## Pruebas manuales

En otra terminal, para **texto**:

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v1/assessments \
  -F 'student_id=11111111-1111-4111-8111-111111111111' \
  -F 'text=Leo sol' \
  -F 'task_instructions=Leer palabras breves' \
  -F 'teacher_context=Ejemplo ficticio de aula'
```

Para **PNG** (usa `image/jpeg` y un archivo `.jpg` si prefieres JPG):

```bash
IMAGE_PATH=/ruta/a/imagen-ficticia.png
curl -sS -X POST http://127.0.0.1:8000/api/v1/assessments \
  -F 'student_id=11111111-1111-4111-8111-111111111111' \
  -F "files=@${IMAGE_PATH};type=image/png" \
  -F 'task_instructions=Leer la consigna de la hoja'
```

Para **MP3**:

```bash
AUDIO_PATH=/ruta/a/lectura-ficticia.mp3
curl -sS -X POST http://127.0.0.1:8000/api/v1/assessments \
  -F 'student_id=11111111-1111-4111-8111-111111111111' \
  -F "files=@${AUDIO_PATH};type=audio/mpeg" \
  -F 'task_instructions=Leer palabras breves en voz alta'
```

Consulta el `id` devuelto:

```bash
curl -sS http://127.0.0.1:8000/api/v1/assessments/ID_DEVUELTO
```

La validación MP3 comprueba frames y duración mediante Mutagen, no decodifica toda la señal. La transcripción y separación consigna/respuesta requieren revisión docente. No se han ejecutado llamadas reales a Gemini ni pruebas de integración con PostgreSQL en P2.
