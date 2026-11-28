# Arquitectura

## Decisiones P0

- Un backend FastAPI versionado en `/api/v1`, empaquetado con uv y layout `src/`.
- Pydantic define datos de entrada y salida; SQLAlchemy define tablas PostgreSQL. No hay creación automática de tablas al arrancar; las migraciones se incorporarán antes de persistir datos.
- El motor SQLAlchemy se crea al inicio y se libera al apagar. La conexión se abre solo al ejecutar una operación, por lo que salud y documentación funcionan sin PostgreSQL.
- Docker Compose levanta PostgreSQL 16 con pgvector, datos persistentes y acceso solo desde el loopback local. El script de inicio habilita la extensión `vector` al crear el volumen por primera vez. La autenticación `trust` es exclusiva del entorno local de desarrollo.
- `PASITO_CORS_ORIGINS` controla los orígenes locales. Variables y credenciales reales se cargan desde el entorno o `.env` ignorado.
- `application/` y `agents/` marcan los límites de los casos de uso e integraciones futuras. No hay agente ni lógica de análisis en P0.

## Flujo conceptual del MVP

1. Docente registra un estudiante con un identificador interno y envía evidencias.
2. El backend valida contenido, tamaño y formato de texto, imagen o audio antes de almacenarlos.
3. Gemini extrae observaciones pedagógicas. RAG las contrasta con fuentes citables.
4. El docente revisa y confirma hallazgos antes de generar una ficha PDF.
5. La ficha completada se sube como nueva evidencia y alimenta el historial.

Los pasos 2 a 5 aún no están implementados. Las observaciones describen desempeño pedagógico y no constituyen diagnóstico clínico.

