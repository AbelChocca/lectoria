# Lectoria — Development Guidelines

Lectoria es un MVP educativo desarrollado por AlpaCrew para Build with Gemini UPC 2026.

## Organización

- Monorepo con `backend/` y `frontend/`.
- Trabaja únicamente en el área solicitada. No modifiques el frontend durante tareas backend ni viceversa.
- Conserva los contratos compartidos y documenta cambios incompatibles en `docs/api-contract.md`.
- Antes de implementar, inspecciona únicamente los archivos relevantes.
- Prioriza el flujo MVP y evita sobreingeniería.

## Calidad

- Código mantenible, tipado y con responsabilidades claras.
- Añade dependencias solo cuando sean necesarias.
- Incluye pruebas proporcionales a los cambios.
- No cambies componentes no relacionados.
- Evita documentación redundante y resultados excesivamente extensos.

## Seguridad y datos

- Nunca leas, imprimas, registres ni publiques credenciales.
- Usa variables de entorno y archivos `.env` ignorados por Git.
- Utiliza datos ficticios para pruebas y demostraciones.
- No almacenes ni publiques innecesariamente datos personales de menores.
- Las observaciones pedagógicas no son diagnósticos clínicos.
- No inventes hallazgos, resultados científicos ni referencias bibliográficas.

## Git y colaboración

- No reinicialices el repositorio.
- No hagas commits, push, merges ni cambies de rama sin autorización.
- No sobrescribas modificaciones existentes de otros integrantes.
- Conserva las convenciones y estructura actual del proyecto.

## Ejecución

- No realices llamadas reales a servicios externos, incluidas las APIs de Gemini, sin autorización explícita.
- No ejecutes operaciones destructivas sobre bases de datos o colecciones vectoriales.
- Al finalizar, informa brevemente cambios, pruebas ejecutadas y limitaciones.
