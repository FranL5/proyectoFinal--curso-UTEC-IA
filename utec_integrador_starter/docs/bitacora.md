# Bitácora del equipo

## Integrantes y acuerdos

| Integrante | Responsabilidad inicial | Revisa el trabajo de |
|---|---|---|
| Juliana | Entorno, workflow de n8n y prompt (tareas 1 y 3) | Luis (procesador Python) |
| Luis | Procesador Python: lectura, validación, estado y errores (tarea 2) | Francisco (pruebas) |
| Francisco | Integración y pruebas (tareas 4 y 5) | Juliana (workflow y prompt) |
| Todo el equipo | Diseño, README, presentación y defensa (tareas 0 y 6) | Entre todos |

**Acuerdos del equipo**

- Nada se integra al repositorio sin que otro integrante lo pruebe y lo lea.
- El resultado esperado de cada prueba se escribe antes de ejecutarla.
- Las claves de Gemini no se guardan en código, configuración, capturas ni en esta bitácora. Cada integrante usa su propia clave.
- Cada sesión de trabajo deja una entrada en esta bitácora.
- Cuando se usa IA se registra para qué y cómo se verificó.
- Todos deben poder explicar las tres partes (Python, n8n y Gemini), no solo la propia.

## Registro de trabajo

### 2026-12-01 — Análisis y diseño (tarea 0)

- **Fecha y participantes:** 2026-12-01 — Juliana, Luis y Francisco
- **Propósito de la sesión:** leer la documentación institucional y las 12 consultas, definir qué hace cada componente y cómo se aplica la política de estados.
- **Cambios realizados y evidencia asociada:** reparto de responsabilidades y acuerdos (esta bitácora); diseño en `docs/diseno.md`.
- **Decisiones y motivos:**
  - Python lee archivos, valida el JSON y guarda el estado; n8n lee la documentación y llama a Gemini; Gemini clasifica y responde o deriva.
  - Las consultas con varias preguntas se derivan completas si una parte no puede responderse (lo pide la especificación).
  - Se distingue negación explícita (permite responder) de ausencia de información (obliga a derivar).
- **Dificultades y cómo se investigaron:** dudas iniciales sobre la diferencia entre categoría `horarios` y fuente `calendario`, y sobre cómo tratar consultas mixtas (`009` y `010`); se resolvió contrastando `especificacion_tecnica.md` con `knowledge/knowledge_base.md`.
- **Uso de IA o ayuda externa y cómo se verificó:** se consultó a Claude para analizar las consultas y proponer el reparto; se contrastó con la especificación técnica y la documentación.
- **Material generado que se corrigió o descartó y motivo:** se descartó la idea de usar RAG por innecesaria para un documento de 3 KB y se corrigió la política de reintentos para alinearla con la especificación (sin bucle infinito).
- **Próximos pasos y responsables:** preparar el entorno en cada computadora — todo el equipo.

### 2026-12-01 — Preparación del entorno (tarea 1)

- **Propósito de la sesión:** que cada integrante tenga n8n, la credencial de Gemini y la documentación funcionando en su computadora.

| Integrante | Fecha | Sistema | Python | n8n | knowledge_base.md montado | Credencial Gemini | Problemas y solución |
|---|---|---|---|---|---|---|---|
| Juliana | 2026-12-01 | Windows | 3.14.0 | 2.46.5 | Sí (3049 bytes) | Conecta OK | Ninguno |
| Luis | 2026-12-06 | Windows | 3.14.0 | 2.46.5 | Sí | Conecta OK | Probó el sistema completo y generó `workflow.json`; falta completar versión exacta de Python/SO |
| Francisco | 2026-12-12 | Windows | 3.14.5 | *Pendiente iniciar Docker Desktop* | *Pendiente* | *Pendiente* | Docker 29.4.3 / Compose v5.1.3 instalados; falta iniciar Docker Desktop y verificar n8n + credencial |

- **Comandos de verificación:** `python --version`, `docker compose exec n8n n8n --version`, `docker compose exec n8n ls -l /files/knowledge/knowledge_base.md`.
- **Uso de IA o ayuda externa y cómo se verificó:** se consultó a Claude por los pasos para crear la credencial; se verificó con la prueba de conexión de n8n.
- **Próximos pasos y responsables:** construir el workflow de n8n (tarea 3) — Juliana.

### 2026-12-04 — Orden del repositorio

- **Fecha y participantes:** 2026-12-04 — Juliana
- **Propósito de la sesión:** revisar el estado del repositorio antes de empezar el workflow.
- **Cambios realizados y evidencia asociada:** se recuperó `docs/diseno.md`, que había quedado en los cambios guardados aparte (stash) de GitHub Desktop sin subirse; se agregaron `.gitignore` y `data/.gitkeep` del starter, que no se habían subido.
- **Dificultades y cómo se investigaron:** al subir el starter no se incluyó `.gitignore` (Windows oculta los archivos que empiezan con punto). Sin él, archivos como `.env` o `config.json` podían terminar en el repositorio. Se detectó un archivo `.env` local con una clave: no llegó a GitHub, pero por precaución se decidió revocarla, generar una nueva y actualizar la credencial de n8n (confirmar cuando esté hecho).
- **Decisiones y motivos:** la clave de Gemini se guarda solo en la credencial de n8n; el proyecto no necesita un `.env`.
- **Uso de IA o ayuda externa y cómo se verificó:** Claude revisó el repositorio y detectó el stash y la falta de `.gitignore`; se verificó en GitHub Desktop que `.env` no aparezca en los cambios.
- **Próximos pasos y responsables:** completar las filas de entorno de Luis y de Francisco; construir el workflow (tarea 3) — Juliana.

### 2026-12-04 — Construcción inicial del workflow de n8n (tarea 3)

- **Fecha y participantes:** 2026-12-04 — Juliana
- **Propósito de la sesión:** construir y exportar la primera versión funcional del workflow de n8n que lee `knowledge_base.md`, arma el prompt, consulta Gemini y devuelve el JSON del contrato.
- **Cambios realizados y evidencia asociada:** commit `a668021` — se exportó el workflow inicial (`Centro Horizonte - Consultas.json` en la raíz) con Webhook POST `/webhook/consultas`, lectura de `/files/knowledge/knowledge_base.md`, nodo `Construir prompt`, `Google Gemini Chat Model` (`gemini-3.5-flash-lite`, `temperature: 0`) y `Normalizar respuesta`.
- **Decisiones y motivos:** se incluyó la documentación completa en el prompt, se aclaró explícitamente que `horarios` y `fuera_de_alcance` no son fuentes válidas y se agregó un nodo Code de normalización para limpiar cercas de código Markdown y garantizar salida JSON.
- **Dificultades y cómo se investigaron:** el export se guardó inicialmente en la raíz del repositorio con el nombre del workflow en lugar de `utec_integrador_starter/workflow.json` (se corrigió en la integración del 12/12).
- **Próximos pasos y responsables:** implementar el procesador Python (tarea 2) — Luis; revisar e integrar el workflow — Francisco.

### 2026-12-06 — Implementación del procesador Python, pruebas unitarias y material de apoyo (tarea 2)

- **Fecha y participantes:** 2026-12-06 — Luis
- **Propósito de la sesión:** construir `processor.py` cumpliendo toda la especificación técnica, añadir pruebas automatizadas y herramientas de apoyo para pruebas y defensa.
- **Cambios realizados y evidencia asociada:** commit `f15c229` (integrado en `main` mediante PR #1 `eca08f7`):
  - `processor.py`: lectura de `config.json` e `inbox/*.txt`, validación estricta del contrato de 6 campos (`validate_response`), persistencia atómica (`.tmp` + `fsync` + `os.replace`), omisión de `resolved`/`needs_review`, reintento de `error` en la siguiente corrida y protección ante estado corrupto (código de salida `3`).
  - `tests/mock_webhook.py` y `tests/test_processor.py`: 26 pruebas unitarias cubriendo camino feliz, persistencia, contrato, errores HTTP/vacío y configuración.
  - `ask.py` y `docs/uso_ask.md`: utilidad para consultas ad-hoc sin modificar `data/state.json`.
  - `workflow.json`: variante del workflow usando `Respond to Webhook` y `chainLlm` con mensaje de sistema.
  - `README.md` (sección de ejecución de `processor.py`), `data/.gitkeep`, `utec_integrador_starter/.gitignore` y `pdf/defensa.pdf`.
- **Decisiones y motivos:** delegar la validación estricta del contrato a Python para no confiar ciegamente en la salida del modelo, persistir de forma atómica para evitar corrupción parcial y usar un `MockWebhook` local para probar el procesador de manera determinista.
- **Próximos pasos y responsables:** integrar y unificar los workflows, completar documentación y ejecutar las pruebas completas (tareas 4, 5 y 6) — Francisco y todo el equipo.

### 2026-12-12 — Integración del PR, unificación de workflow, pruebas técnicas y documentación (tareas 1, 4, 5 y 6)

- **Fecha y participantes:** 2026-12-12 — Francisco
- **Propósito de la sesión:** auditar el repositorio tras el merge del PR #1, corregir inconsistencias, ampliar pruebas técnicas, crear casos propios de prueba y completar la documentación del proyecto.
- **Cambios realizados y evidencia asociada:**
  - **Unificación de workflow:** se eliminó el duplicado `Centro Horizonte - Consultas.json` en la raíz y se unificó en `utec_integrador_starter/workflow.json`, incorporando desde la versión de Juliana la advertencia explícita de fuentes inválidas (`horarios`/`fuera_de_alcance`), reemplazando el ejemplo literal de `consulta_009` por uno sintético para no sesgar la evaluación, y reforzando el nodo Code con guarda de `id` y extracción de respaldo `{...}`.
  - **Casos propios (`inbox/`):** se agregaron `consulta_013.txt` (gestión humana: convenio empresarial), `consulta_014.txt` (fuera de alcance: clima en Montevideo), `consulta_015.txt` (negación explícita: título universitario y certificación internacional) y `consulta_016.txt` (multi-parte mixta: horario + caso excepcional de constancia).
  - **Pruebas automatizadas y CLI:** se amplió `tests/test_processor.py` a **28 pruebas** (agregando fallo de conexión por puerto cerrado e incorporación incremental de nueva consulta); todas pasaron (`Ran 28 tests in 17.055s - OK`). Se ejecutaron además pruebas reales por CLI sobre copia aislada para consulta vacía, fallo de conexión con n8n apagado y archivo de estado corrupto (código `3`, sin sobrescribir).
  - **Documentación:** se creó `docs/pruebas.md` (con resultados técnicos reales y esperados previos de las 16 consultas), se actualizaron `docs/diseno.md` (diseño del workflow, prompt, procesador y corrección de política de reintentos), `docs/bitacora.md`, `README.md` (raíz y starter), `.gitignore` raíz y se creó `presentacion/README.md`.
- **Dificultades y cómo se investigaron:**
  - Existían dos workflows distintos tras el merge; se compararon nodo por nodo para rescatar lo mejor de ambos en un solo `workflow.json`.
  - `docs/diseno.md` mencionaba "máximo de intentos" mientras `processor.py` hace un intento por ejecución; se alineó la documentación con la implementación real.
  - Docker Desktop no estuvo activo en esta sesión, por lo que las corridas reales contra n8n + Gemini quedaron explícitamente marcadas como pendientes en `docs/pruebas.md` sin inventar salidas.
- **Uso de IA o ayuda externa y cómo se verificó:** se utilizó Antigravity (Gemini) para auditar el repositorio, revisar las diferencias entre workflows, ampliar `tests/test_processor.py` y redactar documentación (`pruebas.md`, `diseno.md`, `README.md`, `presentacion/README.md`). Todo se verificó ejecutando las 28 pruebas unitarias (`unittest`), validando `workflow.json` como JSON, ejecutando `processor.py` en escenarios de fallo reales y contrastando cada caso esperado contra `knowledge/knowledge_base.md` y `especificacion_tecnica.md`.
- **Material generado que se corrigió o descartó y motivo:** se descartó mantener dos archivos de workflow en paralelo y se retiró el ejemplo literal de `consulta_009` del prompt para evitar sobreajuste sobre una consulta de evaluación pública.
- **Próximos pasos y responsables:**
  1. Iniciar Docker Desktop en la PC de Francisco, verificar n8n + credencial de Gemini y completar su fila de entorno en esta bitácora — **Francisco**.
  2. Ejecutar las corridas reales contra n8n + Gemini (línea de base `f15c229` vs. `workflow.json` unificado, 12 públicas + 4 propias + persistencia) y volcar los resultados observados en `docs/pruebas.md` — **Francisco**.
  3. Confirmar datos de entorno de Luis, revocación de clave vieja de Juliana y completar los nombres en la portada de `pdf/defensa.pdf` antes de la defensa — **Juliana y Luis**.

### 2026-12-13 — Blindaje del workflow, alternativas de diseño y automatización del protocolo de evaluación (tareas 0, 3, 4 y 5)

- **Fecha y participantes:** 2026-12-13 — Francisco
- **Propósito de la sesión:** evaluar el repositorio contra la rúbrica de 100 puntos (`criterios_evaluacion.md`), reforzar las decisiones justificadas y blindar el workflow y la reproducción de pruebas antes del commit.
- **Cambios realizados y evidencia asociada:**
  - `workflow.json`: se añadió el nodo `Validar solicitud` al inicio (valida `id` y `question` no vacíos antes de leer disco o invocar Gemini) y en `Validar y normalizar` se agregó deduplicación de `sources` y normalización de `sources: null` → `[]` solo en `needs_review`, sin ocultar fuentes inválidas.
  - `docs/diseno.md`: se documentó explícitamente el criterio de elección de categoría principal en consultas con varios temas (`007`–`010`, `016`) y se agregó la tabla completa de alternativas evaluadas y trade-offs.
  - `run_evaluation.py` y `tests/test_processor.py`: se creó un script de reproducción sobre copia aislada que ejecuta en secuencia las 12 consultas públicas, la verificación de idempotencia y la incorporación incremental de las 4 consultas propias, emitiendo la tabla Markdown para `docs/pruebas.md`. Se sumó la prueba unitaria correspondiente (**29/29 pruebas `OK`**).
- **Uso de IA o ayuda externa y cómo se verificó:** se utilizó Antigravity (Gemini) para auditar brechas contra `criterios_evaluacion.md` e implementar `run_evaluation.py` y las mejoras de `workflow.json` y `docs/diseno.md`; se verificó validando el esquema JSON de `workflow.json` y ejecutando `python -m unittest discover -s tests`.
- **Próximos pasos y responsables:** hacer commit/push, ejecutar `python run_evaluation.py` con Docker + n8n activos para volcar las salidas reales en `docs/pruebas.md`, y registrar la revisión cruzada de Juliana y Luis.

### 2026-12-14 — Corridas reales con n8n + Gemini y modificación del prompt (tareas 4 y 5)

- **Fecha y participantes:** 2026-12-14 — Juliana
- **Propósito de la sesión:** ejecutar por primera vez el sistema completo con n8n + Gemini, revisar la calidad de las respuestas y evaluar una modificación con evidencia.
- **Cambios realizados y evidencia asociada:**
  - Línea de base con `python run_evaluation.py`: 16/16 con el estado esperado, 0 errores de contrato, persistencia verificada (12 omitidas en la re-ejecución; 4 procesadas y 12 omitidas al agregar las consultas propias).
  - Modificación del prompt (nodo «Clasificar y responder»): no empezar con «Sí»/«No» y regla para elegir la categoría en consultas con varios temas.
  - Segunda corrida y comparación registradas en `docs/pruebas.md` (secciones 2 a 5). `workflow.json` exportado con la modificación.
- **Decisiones y motivos:** se usó la versión unificada como línea de base en lugar de la versión anterior de Luis, porque esa incluía la `consulta_009` como ejemplo y su resultado no habría sido una medición válida. Se conservó la modificación porque corrigió la contradicción de `consulta_004` y la categoría de `002`, `007` y `016` sin cambiar estados ni romper el contrato.
- **Dificultades y cómo se investigaron:** en la corrida con la modificación, `consulta_002` respondió «19:00 a 19:00». Para saber si lo causaba el cambio se repitió la consulta tres veces con `ask.py`: las tres fueron correctas, por lo que se atribuyó a la variación del modelo y se registró como limitación.
- **Uso de IA o ayuda externa y cómo se verificó:** Claude ayudó a analizar las respuestas y proponer el cambio del prompt. Cada respuesta se contrastó con `knowledge/knowledge_base.md`, y la decisión se tomó con las corridas reales.
- **Próximos pasos y responsables:** prueba de recuperación con n8n detenido; ensayo de la demo — todo el equipo.