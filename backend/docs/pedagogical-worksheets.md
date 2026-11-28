# P3: fichas pedagógicas

La evaluación de P2 permanece en `awaiting_confirmation` hasta que el docente
revise todos sus hallazgos. `POST /api/v1/assessments/{id}/confirm` recibe una
decisión por índice (`approve`, `correct` o `discard`), usando el orden de
`GET /api/v1/assessments/{id}`. Una corrección requiere
`corrected_observation` y puede incluir `corrected_category`. La revisión se
guarda aparte; las evidencias y observaciones originales permanecen intactas.
Una confirmación idéntica se puede repetir; una revisión distinta tras confirmar
requiere una nueva evaluación.

`POST /api/v1/assessments/{id}/worksheet` acepta solo evaluaciones confirmadas
con al menos un hallazgo conservado. Un agente LangChain único consulta primero
`match_literacy_patterns` y después llama a `create_worksheet` con un
`WorksheetPlan` validado. El plan solo puede citar IDs recuperados por RAG e
incluye al menos una fuente de pertinencia directa. Las aplicaciones pedagógicas
extrapoladas se distinguen de los hallazgos documentados. El PDF A4 se guarda
en `PASITO_WORKSHEET_DIR`, privado y fuera de Git. La ruta de descarga
`GET /api/v1/worksheets/{id}/download` responde `application/pdf` sin revelar
la ruta interna. El plan estructurado se devuelve en `WorksheetRead`.

La tool normaliza habilidades contra el vocabulario curado del corpus. Si una
búsqueda con filtro queda vacía, realiza como máximo una búsqueda adicional sin
filtro usando el patrón confirmado; solo conserva resultados directamente
pertinentes y, cuando se conoce la habilidad, compatibles con ella. Los logs
indican `strategy=strict`, `normalized` o `fallback` sin incluir textos del
estudiante. Si Gemini termina sin crear la ficha o agota el grafo, se construye
un plan abierto y determinista desde hallazgos confirmados y fuentes directas
recuperadas. El PDF pasa por la misma validación de citas y seguridad.

La migración [002_pedagogical_worksheets.sql](../migrations/002_pedagogical_worksheets.sql)
añade revisión, plan, una reserva con vencimiento y un índice único por
evaluación. La migración [003_worksheet_ownership.sql](../migrations/003_worksheet_ownership.sql)
añade un token único por intento. Aplica ambas, en orden, antes de arrancar P3:

```bash
# Desde la raíz del repositorio, con Docker disponible:
docker compose up -d db
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/002_pedagogical_worksheets.sql
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/003_worksheet_ownership.sql
```

## Prueba manual con el assessment existente

Estos comandos usan Gemini y PostgreSQL reales **solo cuando tú los ejecutes**.
La evaluación debe existir y contener hallazgos. Revisa su respuesta antes de
confirmarlos; corrige o descarta los que no correspondan. Si ya está `confirmed`,
omite la llamada de confirmación y continúa con la generación.

```bash
cd backend
uv sync
uv run uvicorn lectoria.main:app --reload
```

En otra terminal:

```bash
ASSESSMENT_ID=85bff063-8212-4cc5-815f-02e4d6b7b5d3
assessment_json=$(curl -sS "http://127.0.0.1:8000/api/v1/assessments/$ASSESSMENT_ID")
printf '%s\n' "$assessment_json" | jq .
review_json=$(printf '%s\n' "$assessment_json" | jq '{decisions:[.findings|to_entries[]|{index:.key,action:"approve"}],teacher_notes:"Revisado"}')
# Lee el borrador; cambia a correct o discard donde corresponda antes de enviarlo.
printf '%s\n' "$review_json" | jq .
curl -sS -X POST "http://127.0.0.1:8000/api/v1/assessments/$ASSESSMENT_ID/confirm" \
  -H 'Content-Type: application/json' -d "$review_json" | jq .
worksheet_json=$(curl -sS -X POST "http://127.0.0.1:8000/api/v1/assessments/$ASSESSMENT_ID/worksheet")
printf '%s\n' "$worksheet_json" | jq .
WORKSHEET_ID=$(printf '%s\n' "$worksheet_json" | jq -r .id)
curl -sS -o ficha.pdf "http://127.0.0.1:8000/api/v1/worksheets/$WORKSHEET_ID/download"
file ficha.pdf
uv run python -c 'import pymupdf; d=pymupdf.open("ficha.pdf"); print(d.page_count, "páginas A4")'
```

La llamada de generación puede devolver 409 si hay otra generación en curso,
422 si faltan hallazgos o referencias suficientes, 429 si se agotó la cuota,
504 por tiempo límite y 502 por fallo de agente o PDF. Una reserva fallida pasa
a `failed` y puede reintentarse con el mismo endpoint. El límite por ejecución
es de tres llamadas al modelo, tres llamadas a tools y 70 segundos por defecto.
La reserva dura dos minutos. `complete` y `fail` exigen el token vigente; la
publicación ocurre bajo el bloqueo de la reserva y cada intento usa una ruta
privada distinta. El PDF se analiza antes de publicarse: debe ser legible,
A4, contener el ID en todas sus páginas y tener entre 1 y 12 páginas.
El plan se limita a 16 KiB, ocho referencias y seis ejercicios; sus líneas de
respuesta pueden continuar en la siguiente página.

`ThreadPoolExecutor` no puede interrumpir una llamada ya iniciada por el SDK.
Tras el timeout, ese hilo puede seguir consumiendo tiempo o cuota hasta que
termine la petición del proveedor (configurada con timeout de 20 segundos y
un reintento). El intento vencido no puede publicar ni borrar la ficha de un
reintento; su archivo temporal se limpia cuando el hilo finaliza.
El modelo usa `GOOGLE_API_KEY` desde Settings y omite `temperature` para
modelos Gemini con muestreo fijo. No se imprimen claves ni textos completos en
logs. El modelo y embeddings pueden consumir cuota y tener costo.

El corpus pequeño puede no cubrir todos los patrones; la pertinencia directa
del retriever es una señal de búsqueda, no una medida clínica. La ficha no
diagnostica ni promete eficacia clínica.

## P4: ficha completada

Aplica [004_assessment_followup.sql](../migrations/004_assessment_followup.sql)
una vez sobre la base existente. Después de imprimir y completar la ficha,
sube una foto JPG/PNG; PDF y MP3 no se admiten en este endpoint. La imagen se
valida por bytes, formato y tamaño y se analiza con el mismo caso de uso P2:

```bash
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/004_assessment_followup.sql
curl -fsS -X POST "http://127.0.0.1:8000/api/v1/worksheets/$WORKSHEET_ID/submissions" \
  -F 'file=@/tmp/lectoria-ficha-completada.png;type=image/png' \
  -F 'teacher_observations=Ejemplo ficticio: revisó con apoyo docente' | jq '{id,parent_assessment_id,status,findings}'
```

El nuevo assessment tiene `parent_assessment_id` igual al assessment de la
ficha original y queda en `awaiting_confirmation`. El docente revisa sus
hallazgos con `/confirm` antes de generar otra ficha. No se infieren palabras
esperadas desde el PDF; las comparaciones requieren una referencia docente
verificable. Si la imagen no permite observaciones verificables, el assessment
puede tener cero hallazgos.

## Diagnóstico de errores 502

Arranca Uvicorn en una terminal y conserva su salida de servidor:

```bash
cd backend
uv run uvicorn lectoria.main:app --reload --log-level info 2>&1 | tee /tmp/lectoria-p3-uvicorn.log
```

En otra terminal, repite la solicitud sin incluir evidencias en el comando:

```bash
curl -i -X POST http://127.0.0.1:8000/api/v1/assessments/85bff063-8212-4cc5-815f-02e4d6b7b5d3/worksheet
rg 'worksheet_generation_failed' /tmp/lectoria-p3-uvicorn.log
```

Cada línea JSON incluye `assessment_id`, `stage` (`agent`, `gemini`, `rag`,
`tool` o `pdf`), `exception_type`, un código seguro y `traceback` con nombres
de archivo, función y número de línea. Puede haber varias líneas del mismo
intento cuando un error cruza la tool y el agente. Se omiten deliberadamente
mensajes de excepciones, argumentos, variables locales, prompts y respuestas,
porque los proveedores pueden incluir contenido sensible en ellos. El 502
público conserva el código genérico; la causa se inspecciona en la terminal
de Uvicorn o en el archivo temporal anterior.

El grafo de `create_agent` necesita tres llamadas al modelo y dos llamadas a
tools para búsqueda → ficha → respuesta final. Con los dos middleware actuales,
la prueba local simulada necesitó 15 pasos de grafo; P3 permite 16. Los límites
de tres llamadas al modelo, tres llamadas a tools y el timeout permanecen.
Una búsqueda vacía o solo indirecta, un plan inválido y un error de tool detienen
el recorrido sin nuevos intentos del modelo. Una segunda búsqueda se rechaza
antes de repetir la consulta vectorial.

Para confirmar el recorrido en los logs, busca dos eventos
`worksheet_tool_result` del mismo `assessment_id`: primero
`match_literacy_patterns` con `outcome=success`, `result_count>0` y
`direct_count>0`; después `create_worksheet` con `outcome=success`. Los eventos
`empty`, `insufficient`, `duplicate`, `extra` o `error` indican por qué no se
completó. Solo se registran nombres, estados y conteos, nunca argumentos ni
resultados completos:

```bash
rg 'worksheet_tool_result' /tmp/lectoria-p3-uvicorn.log
```
