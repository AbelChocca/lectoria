# Plan del MVP

| Fase | Estado | Entrega |
| --- | --- | --- |
| P0: base monorepo y backend | IN PROGRESS | API de salud, contratos, configuración, modelos, Compose para PostgreSQL/pgvector, pruebas y CI listos. El entorno impide crear `.git` y ejecutar `uv sync` por acceso a caché; Docker Desktop no está activo para probar el contenedor. |
| P1: ingesta multimodal | TODO | Texto, imagen y audio; validación de contenido, tamaño y formato; persistencia y migraciones. |
| P2: análisis y evidencia científica | TODO | Extracción Gemini, RAG con citas, revisión docente y trazabilidad. |
| P3: fichas y ciclo de seguimiento | TODO | PDF personalizado, subida de fichas completadas e historial. |
| P4: demo y presentación | TODO | Flujo integral, materiales de demo y revisión de seguridad. |

Estados permitidos: TODO, IN PROGRESS y DONE. Se actualiza el estado al cerrar cada fase.

