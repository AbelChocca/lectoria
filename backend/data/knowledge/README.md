# AlpaCrew — corpus RAG inicial (6 fuentes)

Este paquete contiene fichas **parafraseadas en español** a partir de seis fuentes públicas consultadas el 27-11-2026. No son copias de artículos completos ni un corpus de entrenamiento clínico.

- `knowledge_chunks.jsonl`: registros para embeddings (campo `embedding_text`) y metadatos de filtros, trazabilidad y límites.
- `knowledge_chunks.csv`: alternativa tabular legible.
- `sources.json`: catálogo bibliográfico y alcance de lectura.

## Uso
1. Leer cada línea de JSONL como documento independiente.
2. Generar embedding **solo** de `embedding_text`; guardar todos los otros campos como metadatos/payload (en caso de limitaciones de payload, guardar listas como JSON).
3. Filtrar por `modalities` y `skills`, y recuperar `source_id`, `source_url`, `section`, `evidence_basis` y `limitations` en la respuesta.
4. Devolver los candidatos como **soporte y límites**, nunca como prueba de que un estudiante tenga dislexia.
5. Mantener datos personales de menores en una capa separada y protegida: **nunca indexar voces, imágenes, nombres o hojas completadas en el corpus científico público**.
6. Si `evidence_basis` es `pedagogical_extrapolation` o `implementation_inference`, no atribuir esa propuesta como hallazgo probado por la fuente.

## Cobertura de fuentes
- PLOS2020: artículo completo; describe 32 tareas de Dytective y evaluación con participantes de 7 a 17 años.
- IDA_EVAL: artículo profesional de evaluación.
- FRONTIERS2017: artículo completo de Frontiers (PMC bloqueó el acceso directo).
- PROSODY2019: **solo resumen de PubMed**, no texto completo.
- IDA_LITERACY: página con principios de alfabetización estructurada.
- IES2016: **solo la página de recomendaciones**, no se examinó el PDF completo.

## Precaución científica
Los datos del CSV de Dytective describen rendimiento en tareas específicas y no validan la predicción de riesgo de dislexia desde imágenes, audios o textos escolares arbitrarios. Las observaciones de errores deben contrastarse con edad, consigna, modalidad, calidad de captura y seguimiento docente.

## Protección de licencia
Los fragmentos son paráfrasis originales con URLs y referencias. Antes de redistribuir el texto completo de un artículo, revisa su licencia y permisos correspondientes.
