# Reglas de desarrollo Pasito

- Cambia solo la parte de la que eres responsable. `frontend/` pertenece al equipo frontend.
- Mantén rutas versionadas bajo `/api/v1` y esquemas Pydantic explícitos. No simules hallazgos, citas ni diagnósticos.
- Añade dependencias solo al usarlas. Usa Python 3.12, uv, Ruff y pytest.
- Pruebas locales sin Gemini ni PostgreSQL externo. Usa datos ficticios; nunca datos reales de menores.
- Credenciales solo mediante entorno o `.env` ignorado. No registres claves ni contenido de evidencias en logs.
- Valida tipo real, tamaño y formato antes de aceptar archivos en P1.
- Prefiere cambios pequeños, contratos claros y documentación breve. Lee archivos relevantes antes de editarlos y evita contextos o salidas de herramientas innecesarios para ahorrar tokens.
- Antes de cerrar un cambio backend, ejecuta `uv run ruff check .` y `uv run pytest` desde `backend/`.

