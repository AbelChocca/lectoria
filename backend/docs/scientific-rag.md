# Base científica RAG

## Flujo

`data/knowledge/knowledge_chunks.jsonl` contiene 25 fragmentos de seis fuentes; `sources.json` aporta la bibliografía. El loader valida IDs, contenido y fuente, usa `embedding_text` para indexar (o `content` si falta) y conserva texto original, procedencia, aplicaciones y limitaciones en JSONB. `ScientificKnowledgeRetriever` devuelve documentos y límites para la futura herramienta `match_literacy_patterns`; no es un agente ni produce inferencias clínicas.

`data/datasets/Dyt-desktop.csv` es **otro tipo de dato**: se puede leer con UTF-8 y separador `;`, tiene 3644 filas y 197 columnas de características demográficas, métricas de 32 tareas (`Clicks`, `Hits`, `Misses`, `Score`, `Accuracy`, `Missrate`) y la columna `Dyslexia`. No se convierte en embeddings, no se entrena ningún modelo y no se infiere una condición clínica a partir de sus filas.

## Configuración y comandos

Desde la raíz del repositorio, `docker compose up -d db` inicia PostgreSQL con pgvector. Copia `backend/.env.example` a `backend/.env` solo si aún no tienes un `.env`; nunca reemplaces una clave existente. `GOOGLE_API_KEY` se lee como `SecretStr` por Pydantic Settings y se extrae únicamente al construir el cliente Gemini en una operación real. No se usa Vertex AI.

Desde `backend/`:

```bash
uv sync
uv run python scripts/ingest_knowledge.py --dry-run
uv run python scripts/ingest_knowledge.py
uv run python scripts/search_knowledge.py "fluidez en lectura oral" --skill fluidez --modality audio --limit 3
```

La búsqueda admite `--pretty` para JSON indentado. Los errores van a stderr; stdout contiene solo JSON cuando la operación tiene éxito.

La ingesta real requiere Docker activo, conexión a PostgreSQL y una API key válida. `--dry-run` no crea clientes externos ni genera embeddings. La colección es `lectoria_literacy_evidence`; `RAG_INGEST_BATCH_SIZE` limita el lote (5 por defecto). Los IDs del JSONL se usan en pgvector y se comparan hashes del texto y metadatos antes de pedir embeddings. Un fragmento cambiado se actualiza con upsert; los demás se omiten sin vaciar la colección. No ejecutes la ingesta real durante pruebas automatizadas.

`GOOGLE_EMBEDDING_MODEL=gemini-embedding-001` y `GOOGLE_EMBEDDING_DIMENSIONS=1536` usan una [dimensión recomendada por Google](https://developers.googleblog.com/en/gemini-embedding-available-gemini-api/) dentro del [límite de 2000 dimensiones indexables](https://github.com/pgvector/pgvector#supported-types) para `vector`. El adaptador comprueba la longitud devuelta por Gemini. Cambiar modelo exige reindexar en una colección separada; cambiar dimensiones puede exigir además una tabla o base vectorial nueva, o una migración deliberada. Las búsquedas aplican filtros exactos de habilidad y modalidad en JSONB y devuelven IDs, texto original, fuente y limitaciones, sin convertir similitud en probabilidad clínica.

## Ranking y contrato público

El retriever pide a pgvector `min(max(limit × 3, 12), 100)` candidatos mediante los mismos filtros estrictos de habilidad y modalidad; los comprueba de nuevo antes de devolverlos. Usa la [distancia coseno que devuelve `similarity_search_with_score`](https://github.com/langchain-ai/langchain-postgres/blob/main/langchain_postgres/vectorstores.py) (menor es más cercano). No la publica como probabilidad ni como nivel de evidencia.

La clasificación es determinista. Se comparan los términos de la consulta, sin artículos y preposiciones comunes, con `topic` y `observable_patterns`; se excluyen los términos ya usados como filtros cuando quedan otros términos de contexto. Una coincidencia temática con `evidence_basis=source_summary` queda `direct`. Una extrapolación o inferencia temática queda `indirect`. Las coincidencias solo en `content`, `skills` o `pedagogical_applications` también son `indirect`. Si no hay coincidencia textual, se conserva como `indirect` únicamente un candidato con similitud coseno positiva (distancia menor que 1); los demás se omiten. Dentro de cada grupo ordena por distancia coseno y luego por ID. Esta señal es de pertinencia a la consulta, no de eficacia de una intervención.

El DTO público incluye `id`, `content`, fuente, título, tema, habilidades, modalidades, patrones, aplicaciones, bibliografía, límites, `evidence_basis`, `evidence_strength`, `access_scope`, `clinical_use`, `relevance` y `relevance_basis`. No incluye claves `filter_*`, hashes, texto duplicado ni distancia vectorial. `source_summary` no equivale a evidencia fuerte; el nivel se muestra solo si el corpus lo proporciona. Las aplicaciones derivadas y sus limitaciones permanecen separadas del contenido documentado.

Las coincidencias léxicas son una señal simple: paráfrasis sin palabras comunes dependen de la similitud vectorial y pueden quedar como indirectas. El corte en coseno positivo es un criterio geométrico neutral, no un umbral calibrado de calidad; debe evaluarse con consultas docentes antes de usarlo para decisiones importantes.

Cada fragmento nuevo o modificado consume solicitudes y cuota de Gemini; consulta los [precios vigentes](https://ai.google.dev/gemini-api/docs/pricing/) y [límites vigentes](https://ai.google.dev/gemini-api/docs/rate-limits) antes de una ingesta grande. La ingesta por lotes reduce ráfagas, pero no elimina costos ni errores de cuota. Las fuentes tienen coberturas distintas: algunas fichas derivan solo de resúmenes o páginas de recomendaciones. `evidence_basis` y `clinical_use` deben acompañar cualquier respuesta; una extrapolación pedagógica no se atribuye como resultado experimental de la fuente.

