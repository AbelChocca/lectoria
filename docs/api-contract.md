# Contrato API para frontend

Base local: `http://127.0.0.1:8000/api/v1`. JSON salvo descargas y futuras cargas de archivos. IDs UUID, fechas ISO 8601 UTC. Los nombres y textos de ejemplo son ficticios. OpenAPI del endpoint implementado: `/openapi.json`; UI: `/docs`.

## Estado P0

| Método | Ruta | Estado | Respuesta prevista |
| --- | --- | --- | --- |
| GET | `/health` | Implementado | `200` `{"status":"ok"}` |
| POST | `/students` | Previsto | `201` `StudentRead` |
| GET | `/students/{id}` | Previsto | `200` `StudentRead` |
| POST | `/assessments` | Previsto | `202` `AssessmentRead` |
| GET | `/assessments/{id}` | Previsto | `200` `AssessmentRead` |
| POST | `/assessments/{id}/confirm` | Previsto | `200` `AssessmentRead` |
| POST | `/assessments/{id}/worksheet` | Previsto | `202` `WorksheetRead` |
| GET | `/worksheets/{id}/download` | Previsto | `200` `application/pdf` |
| POST | `/worksheets/{id}/submissions` | Previsto | `202` confirmación de recepción |
| GET | `/students/{id}/history` | Previsto | `200` `StudentHistory` |

Las rutas previstas **no están expuestas** en P0; responderán `404` hasta implementarse. No se devuelven análisis ficticios. Los códigos previstos pueden ajustarse con el equipo frontend antes de P1.

## Datos y ejemplos

### Estudiantes

`POST /students`:

```json
{"display_name":"Estudiante de prueba A","grade_level":"2.º primaria","notes":"Observación ficticia"}
```

`StudentRead` añade `id` y `created_at`:

```json
{"id":"11111111-1111-4111-8111-111111111111","display_name":"Estudiante de prueba A","grade_level":"2.º primaria","notes":"Observación ficticia","created_at":"2026-11-27T12:00:00Z"}
```

### Evidencias y evaluaciones

`EvidenceCreate` tiene `kind` (`text`, `image`, `audio`, `worksheet`), `text` para texto, y `file_name`/`media_type` para archivos. En P1 se definirá el transporte binario, posiblemente `multipart/form-data`; el nombre de archivo por sí solo nunca será evidencia suficiente. Se validarán bytes, tamaño y formato real.

`POST /assessments` previsto:

```json
{"student_id":"11111111-1111-4111-8111-111111111111","evidence":[{"kind":"text","text":"Ejemplo ficticio: lectura de palabras breves."}],"teacher_context":"Actividad de aula ficticia"}
```

`AssessmentRead` incluye `id`, `student_id`, `status` (`draft`, `awaiting_confirmation`, `confirmed`), `findings` y `created_at`. Cada hallazgo tiene `category`, `observation`, `evidence_ids` y `source_refs`. `source_refs` solo contendrá fuentes verificables cuando exista RAG.

`POST /assessments/{id}/confirm` previsto:

```json
{"accepted_finding_indexes":[0],"teacher_notes":"Revisado por docente"}
```

### Fichas e historial

`POST /assessments/{id}/worksheet` recibe `{"instructions":"Incluir espacio para observaciones"}`. `WorksheetRead` incluye `id`, `assessment_id`, `status` (`pending`, `ready`) y `created_at`. La descarga PDF estará disponible solo al estar `ready`.

`POST /worksheets/{id}/submissions` recibirá el archivo completado y `teacher_observations`. El formato exacto de carga se cerrará en P1/P2. `StudentHistory` contiene `student_id`, `assessments` y `worksheets`.

Los errores implementados usan `{"error":{"code":"http_error","message":"..."}}`; la validación usa `validation_error` y el fallo interno usa `internal_error` sin exponer detalles privados.

