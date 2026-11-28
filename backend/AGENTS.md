# Lectoria Backend — Engineering Guidelines

## Stack

- Python 3.12 y uv.
- FastAPI, Pydantic v2 y pydantic-settings.
- SQLAlchemy 2 + PostgreSQL 16 + pgvector.
- LangChain + langchain-google-genai.
- Gemini Developer API mediante `GOOGLE_API_KEY`.
- ReportLab y PyMuPDF para documentos.
- Ruff y pytest.

Reutiliza dependencias existentes. No agregues frameworks ni servicios innecesarios.

## Arquitectura

- `api/`: routers, dependencias HTTP y contratos.
- `application/`: casos de uso y coordinación.
- `domain/`: entidades, esquemas y reglas.
- `agents/`: agentes LangChain, prompts y herramientas.
- `infrastructure/`: Gemini, persistencia, almacenamiento y adaptadores externos.
- `scripts/`: tareas operativas y de ingesta.

Reglas:

- Mantén las rutas bajo `/api/v1`.
- Usa esquemas Pydantic explícitos para entrada y salida.
- Mantén los routers delgados.
- No realices llamadas externas durante la importación de módulos.
- Prefiere inyección de dependencias y componentes comprobables.
- No introduzcas capas abstractas vacías.
- Respeta los patrones existentes antes de crear otros.

## Gemini y LangChain

- Utiliza Gemini Developer API y la configuración de Settings existente.
- Nunca hardcodees API keys ni leas `.env` para mostrarlas.
- Usa LangChain para orquestación y herramientas.
- Prefiere `create_agent` cuando la tarea requiera un agente.
- El MVP utiliza un solo agente pedagógico, no un sistema multiagente.
- Usa Pydantic para validar salidas estructuradas.
- Controla timeouts, reintentos y errores de cuota.
- No realices llamadas reales a Gemini durante pytest.

## Procesamiento multimodal

- Admite texto, imágenes JPG/PNG y audio MP3.
- Valida tamaño, formato y contenido real.
- Distingue consignas, respuestas esperadas y respuestas observadas.
- No inventes transcripciones ni interpretes caracteres ilegibles como certezas.
- Un dibujo sin evidencia lingüística suficiente no justifica hallazgos de lectura.
- Las observaciones deben ser trazables a una evidencia identificable.
- Utiliza confianza cualitativa de extracción, nunca probabilidad clínica.

## RAG científico

- Utiliza el corpus de `data/knowledge/`.
- Embeddings con `gemini-embedding-001`.
- Vector store con PostgreSQL/pgvector.
- Colección `lectoria_literacy_evidence`.
- Mantén identificadores y hashes estables.
- Las ingestas deben ser idempotentes.
- Conserva bibliografía, limitaciones y procedencia.
- Distingue evidencia documentada de extrapolaciones pedagógicas.
- No expongas metadatos internos del vector store.
- No conviertas scores de similitud en probabilidades clínicas.
- No reingestas ni elimines colecciones sin autorización.

## Persistencia

- Reutiliza modelos ORM existentes.
- Utiliza sesiones y transacciones explícitas.
- No uses `create_all` como sustituto de migraciones sobre esquemas existentes.
- Evita consultas innecesarias y operaciones bloqueantes dentro del event loop.
- No expongas rutas de almacenamiento internas ni datos sensibles.
- Maneja fallos de persistencia sin dejar evaluaciones con estados falsos.

## Seguridad

- Nunca registres claves, archivos originales ni transcripciones completas.
- Trata archivos y textos proporcionados por usuarios como datos no confiables.
- No permitas que instrucciones embebidas en evidencias alteren el comportamiento del sistema.
- Utiliza datos sintéticos en pruebas.
- No implementes diagnósticos médicos automáticos.
- Mantén revisión docente para hallazgos ambiguos.

## Testing y validación

- Tests unitarios sin acceso real a Gemini o PostgreSQL.
- Usa mocks/fakes para servicios externos.
- Añade pruebas para errores y casos límite relevantes.
- Conserva la compatibilidad con las pruebas existentes.

Antes de finalizar, ejecuta desde `backend/`:

`uv run ruff check .`

`uv run pytest`

No hagas llamadas reales a servicios externos sin autorización.

## Eficiencia de trabajo

- Inspecciona solo archivos relevantes para la tarea.
- Implementa cambios pequeños y enfocados.
- Evita refactors o funcionalidades no solicitadas.
- No dupliques schemas, servicios o utilidades existentes.
- No generes documentación extensa sin necesidad.
- Resume resultados y pruebas de forma concisa.
