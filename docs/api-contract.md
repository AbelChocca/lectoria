# Contrato API Lectoria

Base: `http://127.0.0.1:8000/api/v1`. OpenAPI: `/openapi.json`; UI: `/docs`. IDs UUID y fechas ISO 8601. Todas las evidencias de ejemplo deben ser ficticias.

| Método | Ruta | Estado | Respuesta |
| --- | --- | --- | --- |
| GET | `/health` | Implementado | `200` `{"status":"ok"}` |
| POST | `/assessments` | Implementado | `201` `AssessmentRead` |
| GET | `/assessments/{id}` | Implementado | `200` `AssessmentRead` |
| POST | `/assessments/{id}/confirm` | Implementado | `200` `AssessmentRead` |
| POST | `/assessments/{id}/worksheet` | Implementado | `200` `WorksheetRead` |
| GET | `/worksheets/{id}/download` | Implementado | `200` `application/pdf` |
| POST | `/worksheets/{id}/submissions` | Implementado | `201` `AssessmentRead` |
| POST/GET | `/students`, `/students/{id}` | Pendiente | — |
| GET | `/students/{id}/history` | Pendiente | — |

`POST /assessments` usa `multipart/form-data`: `student_id` UUID, `text` opcional, `files` repetible para JPG/PNG/MP3, `teacher_context` y `task_instructions` opcionales. Requiere al menos una evidencia. `AssessmentRead` incluye `id`, `student_id`, `parent_assessment_id` (UUID o `null`), `status`, `findings`, `evidence`, `warnings`, `task_instructions`, `requires_teacher_review` y `created_at`. Las evidencias originales no se modifican al confirmar hallazgos.

`POST /assessments/{id}/confirm` recibe una decisión por cada índice de hallazgo del GET, con `approve`, `correct` o `discard`:

```json
{"decisions":[{"index":0,"action":"correct","corrected_category":"ortografía","corrected_observation":"Ejemplo ficticio: omitió una letra al escribir una palabra"}],"teacher_notes":"Revisión ficticia"}
```

`POST /assessments/{id}/worksheet` no lleva cuerpo. Requiere assessment confirmado con hallazgos y fuentes directas recuperadas. Devuelve `WorksheetRead` con `id`, `assessment_id`, `status`, `plan` y `created_at`; repetirlo devuelve la misma ficha. `GET /worksheets/{id}/download` devuelve solo el PDF, sin ruta privada.

`POST /worksheets/{id}/submissions` usa `multipart/form-data` con `file` JPG/PNG de una ficha completada y `teacher_observations` opcional. Devuelve un `AssessmentRead` nuevo en `awaiting_confirmation`; `parent_assessment_id` es el ID del assessment original. Puede contener cero hallazgos si la imagen es insuficiente. El docente debe confirmar sus hallazgos antes de solicitar otra ficha. Ejemplo:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/worksheets/00000000-0000-4000-8000-000000000001/submissions \
  -F 'file=@/tmp/ficha-ficticia.png;type=image/png' \
  -F 'teacher_observations=Ejemplo ficticio'
```

Los errores usan `{"error":{"code":"http_error","message":"..."}}`; las validaciones usan `validation_error`. 409 indica estado incompatible, 422 evidencia/referencias insuficientes, 429 cuota del proveedor y 504 timeout. No se exponen prompts ni rutas privadas.
