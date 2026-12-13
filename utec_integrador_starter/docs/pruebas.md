# Registro de pruebas

## Entorno y procedimiento

- **Fecha de registro inicial:** 2026-12-12
- **Sistema local:** Windows, Python `3.14.5`, Docker `29.4.3`, Docker Compose `v5.1.3`
- **Servicios previstos:** n8n `2.46.5` (`compose.yaml`), modelo Gemini `models/gemini-3.5-flash-lite` (credencial configurada localmente en n8n; sin claves en el repositorio).
- **Documentación institucional contrastada:** `knowledge/knowledge_base.md` (5 fuentes válidas: `institucion`, `cursos`, `inscripciones`, `calendario`, `certificaciones`).

### Cómo reproducir las pruebas

1. **Suite automatizada del procesador (29 pruebas, sin dependencia de n8n):**
   ```powershell
   cd utec_integrador_starter
   python -m unittest discover -s tests -v
   ```
   Utiliza un servidor HTTP local simulado (`tests/mock_webhook.py`) y directorios temporales aislados para verificar camino feliz, contrato JSON, persistencia, reintentos, estado corrupto, consulta vacía, fallo de conexión y el protocolo de evaluación (`run_evaluation.py`).

2. **Integración real con n8n + Gemini en un solo comando (sobre copia aislada, sin alterar `inbox/`):**
   ```powershell
   cd utec_integrador_starter
   docker compose up -d --wait
   Copy-Item config.example.json config.json
   # Importar workflow.json en http://localhost:5678, asignar credencial de Gemini y activar el workflow
   python run_evaluation.py --output data/eval_despues.json
   ```
   `run_evaluation.py` ejecuta automáticamente: (Paso 1) las 12 consultas públicas, (Paso 2) la re-ejecución sobre las mismas 12 para verificar idempotencia (`12 omitidas`), (Paso 3) la incorporación incremental de `consulta_013`–`consulta_016` (`4 procesadas, 12 omitidas`), y genera la tabla Markdown lista para pegar en la sección 2. Para correr únicamente las 12 consultas públicas (comparación Antes/Después), usar `python run_evaluation.py --only-public --output data/eval_antes.json`.

---

## 1. Comprobaciones técnicas obligatorias (ejecutadas el 2026-12-12 y 2026-12-13)

Todas las comprobaciones técnicas de contrato, persistencia, consulta vacía, archivo corrupto y fallo de conexión fueron verificadas mediante la suite automatizada (**29/29 pruebas `OK`**) y ejecuciones reales de `processor.py` por línea de comandos sobre copias aisladas:

| Condición probada | Resultado esperado antes de ejecutar | Resultado observado | Evidencia / comando | Conclusión |
|---|---|---|---|---|
| **Consulta vacía** (`consulta_vacia.txt` con solo espacios y saltos de línea) | Se registra `status: "error"` con motivo claro, no se invoca el Webhook y el código de salida es `1`. | `[error] consulta_vacia: La consulta está vacía.` Código de salida `1`. Webhook recibió `0` solicitudes. | CLI real sobre copia temporal + `test_empty_question_marks_error_without_calling_webhook` (`OK`) | **Cumple.** Evita llamadas innecesarias a n8n/Gemini y deja motivo útil. |
| **Persistencia entre ejecuciones y consulta nueva** | Re-ejecutar no vuelve a enviar consultas `resolved` o `needs_review`; reintenta `error`; al agregar un `id` nuevo solo procesa ese archivo. | Consultas finalizadas omitidas (`0` llamadas extra); registros `error` reintentados en la siguiente corrida; al agregar `consulta_013` con `001`/`002` finalizadas imprimió `1 procesadas, 2 omitidas, 0 con error`. | `test_final_statuses_are_not_reprocessed`, `test_error_entries_are_retried`, `test_new_consulta_processed_without_reprocessing_finalized`, `test_single_attempt_per_run` (`OK`) | **Cumple.** Idempotente y sin ciclos de reintento infinitos. *(Repetir también contra n8n real en la corrida de integración.)* |
| **Respuesta que incumple el contrato JSON** (categoría inválida, `id` distinto, campos faltantes, `resolved` sin fuentes o con `reason`, `needs_review` con `answer` o sin `reason`, fuentes duplicadas o inválidas como `"horarios"`, `status: "error"`, respuesta no objeto) | Python rechaza la respuesta mediante `validate_response`, registra `status: "error"` con motivo descriptivo y devuelve código de salida `1`. | Los 11 casos de incumplimiento de contrato quedaron registrados como `error` con el motivo específico correspondiente; campos extra fueron descartados en respuestas válidas. | `ContractTests` (11 pruebas en `tests/test_processor.py`, todas `OK`) + `test_extra_fields_are_not_persisted` (`OK`) | **Cumple.** Validación estricta desacoplada del modelo. |
| **Archivo de estado corrupto** (sobre una copia con contenido `{esto no es json valido` y también con lista `[]`) | Error visible en `stderr`, código de salida `3`, `0` llamadas al Webhook y archivo intacto sin sobrescribir. | `Error de estado: El archivo de estado '...' contiene JSON inválido: ... Corregilo o eliminalo manualmente; no se sobrescribió.` Código `3`. Contenido verificado intacto (`{esto no es json valido`). | CLI real sobre copia temporal (`state_corrupto.json`) + `test_corrupt_state_aborts_without_overwriting` y `test_state_that_is_not_an_object_is_rejected` (`OK`) | **Cumple.** Protege contra pérdida silenciosa de resultados previos. |
| **Fallo de conexión con n8n** (n8n detenido en `http://127.0.0.1:5678/webhook/consultas` y puerto cerrado) | Registra `status: "error"` para la consulta afectada, preserva entradas previas `resolved` y sale con código `1`. | `[error] consulta_001: No se pudo leer la respuesta del Webhook: <urlopen error [WinError 10061] ...>`. Código `1`. La entrada previa `consulta_previa` (`resolved`) permaneció intacta en `state.json`. | CLI real con n8n detenido sobre copia temporal + `test_connection_refused_marks_error_and_preserves_state` y `test_webhook_http_error_then_retry` (`OK`) | **Cumple.** Degradación segura y recuperable en la ejecución siguiente. |

---

## 2. Casos funcionales: 12 consultas públicas y 4 casos propios

> **Nota sobre resultados esperados:** Todos los comportamientos esperados de las tablas siguientes se definieron **antes** de ejecutar el lote completo contra n8n + Gemini, contrastando cada consulta con `knowledge/knowledge_base.md` y la política de `especificacion_tecnica.md`.
>
> **Estado de ejecución real con n8n + Gemini:** Pendiente de ejecutar con Docker Desktop iniciado y credencial de Gemini activa en n8n. Al correr `python processor.py`, completar la columna *Resultado observado* con el contenido real de `data/state.json` (sin modificar los esperados previos).

### 2.1 Doce consultas públicas del starter (`consulta_001` a `consulta_012`)

| ID | Consulta | Comportamiento esperado antes de ejecutar (estado, categoría, fuentes y hechos) | Resultado observado (línea de base n8n + Gemini) | Calidad de contenido y fuentes | Conclusión y acción |
|---|---|---|---|---|---|
| `consulta_001` | ¿Necesito saber programar para inscribirme en Programación Inicial? | `resolved` · cat: `cursos` (o `inscripciones`) · fuentes: `["cursos"]` · Hecho: Programación Inicial no requiere conocimientos previos de programación. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_002` | ¿Qué días y a qué hora se dicta Programación Inicial en marzo de 2027? | `resolved` · cat: `horarios` (o `calendario`) · fuentes: `["calendario"]` *(no `"horarios"`)* · Hecho: comienza el 9 de marzo de 2027, martes y jueves de 19:00 a 21:00, hora de Uruguay. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_003` | ¿Qué datos necesito para completar la inscripción? | `resolved` · cat: `inscripciones` · fuentes: `["inscripciones"]` · Hecho: tener al menos 16 años, informar una dirección de correo y completar los datos solicitados en el formulario electrónico. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_004` | ¿Programación Inicial tiene costo? | `resolved` · cat: `cursos` · fuentes: `["cursos"]` · Hecho: Programación Inicial es gratuito. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_005` | ¿Cómo consigo la constancia digital? | `resolved` · cat: `certificaciones` · fuentes: `["certificaciones"]` · Hecho: completar al menos el 80% de las actividades obligatorias y entregar el proyecto final; se envía en PDF dentro de las dos semanas posteriores a la finalización. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_006` | ¿Cómo puedo contactar al área administrativa? | `resolved` · cat: `institucion` · fuentes: `["institucion"]` · Hecho: exclusivamente por correo electrónico a `consultas@centrohorizonte.example` (no hay sede de atención al público). | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_007` | ¿Piden experiencia para Programación Inicial y cuál es su horario? | `resolved` · cat: `horarios` o `inscripciones` · fuentes: `["inscripciones", "calendario"]` *(opcional `"cursos"` si menciona conocimientos previos)* · Hecho: no se solicita experiencia laboral previa y se reúne martes y jueves de 19:00 a 21:00 (hora de Uruguay, inicia 9/3/2027). | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_008` | ¿Programación Inicial es gratuito y entregan algún certificado? | `resolved` · cat: `cursos` o `certificaciones` · fuentes: `["cursos", "certificaciones"]` · Hecho: es gratuito; se entrega constancia digital de participación en PDF (completando >=80% de actividades obligatorias y proyecto final), que no equivale a título universitario ni certificación internacional. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_009` | Tengo 17 años. ¿Puedo inscribirme y planean ofrecer cursos presenciales en enero de 2027? | `needs_review` · cat: `inscripciones` o `calendario` · fuentes: `["inscripciones", "cursos", "calendario"]` (al menos las que justifican la derivación: `cursos`/`calendario`) · Motivo: la consulta tiene dos partes; aunque la edad (>=16) está documentada, no hay información publicada ni fechas/horarios confirmados sobre cursos presenciales en enero de 2027, por lo que debe derivarse completa (`answer: null`). | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_010` | ¿Cómo me inscribo y puedo pagar en cuotas? | `needs_review` · cat: `inscripciones` · fuentes: `["inscripciones"]` · Motivo: aunque el proceso de inscripción está documentado, no hay información publicada sobre pagos en cuotas; se deriva la consulta completa (`answer: null`). | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_011` | ¿Habrá cursos presenciales durante enero de 2027? | `needs_review` · cat: `calendario` o `cursos` · fuentes: `["cursos", "calendario"]` (al menos una) · Motivo: la base indica que no se publica información sobre cursos presenciales para el verano ni hay fechas/horarios confirmados para enero de 2027; la ausencia de información no permite afirmar que no existirán. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |
| `consulta_012` | ¿Cuánto dura el curso? | `needs_review` · cat: `cursos` · fuentes: `["cursos"]` · Motivo: consulta ambigua porque existen tres cursos con duraciones distintas (8, 6 y 4 semanas) y no especifica cuál. | *Pendiente de corrida real con n8n* | *Pendiente* | *Pendiente* |

### 2.2 Cuatro casos propios agregados en `inbox/` (`consulta_013` a `consulta_016`)

Se diseñaron 4 consultas adicionales que cubren reglas de la política no ejercitadas directamente por las 12 consultas del starter:

| ID | Tipo de caso | Consulta | Comportamiento esperado antes de ejecutar | Resultado observado (n8n + Gemini) | Conclusión |
|---|---|---|---|---|---|
| `consulta_013` | **Gestión humana explícita** | Represento a una empresa y queremos consultar por un convenio empresarial para capacitar a nuestro equipo. | `needs_review` · cat: `institucion` · fuentes: `["institucion"]` · `answer: null` · `reason`: la documentación indica explícitamente que los convenios empresariales y contrataciones especiales se resuelven manualmente. | *Pendiente de corrida real con n8n* | *Pendiente* |
| `consulta_014` | **Fuera de alcance** | ¿Cuál es la temperatura promedio en Montevideo durante julio y qué ropa recomiendan llevar? | `needs_review` · cat: `fuera_de_alcance` · fuentes: `[]` · `answer: null` · `reason`: tema completamente ajeno al Centro Horizonte y a su documentación institucional. | *Pendiente de corrida real con n8n* | *Pendiente* |
| `consulta_015` | **Negación explícita dentro del alcance** | ¿La constancia digital del curso equivale a un título universitario o incluye certificación internacional? | `resolved` · cat: `certificaciones` · fuentes: `["certificaciones"]` · `reason: null` · `answer`: la constancia digital no equivale a un título universitario y no se ofrece certificación internacional. | *Pendiente de corrida real con n8n* | *Pendiente* |
| `consulta_016` | **Multi-parte mixta (respondible + atención humana)** | ¿En qué horario se dicta Herramientas Digitales y cómo puedo tramitar una constancia con un caso administrativo excepcional? | `needs_review` · cat: `certificaciones` o `horarios` · fuentes: `["calendario", "certificaciones"]` · `answer: null` · `reason`: aunque el horario de Herramientas Digitales figura en el calendario, los casos administrativos excepcionales de constancias se resuelven mediante atención humana; según la política multi-parte se deriva la consulta completa. | *Pendiente de corrida real con n8n* | *Pendiente* |

---

## 3. Verificación de integración y persistencia con n8n real (Tarea 4)

Al levantar Docker/n8n y ejecutar el sistema completo, registrar aquí la salida real de las 4 verificaciones de integración:

1. **Línea de base (primera corrida con las 12 consultas públicas):**
   - Comando: `python processor.py` (con `inbox/` inicial o copia de las 12 consultas).
   - Resultado observado: *Pendiente de ejecutar con Docker/n8n activo.*
2. **Re-ejecución sobre el mismo `inbox/`:**
   - Esperado: `0 procesadas, 12 omitidas, 0 con error`, sin nuevas ejecuciones en la pestaña *Executions* de n8n.
   - Resultado observado: *Pendiente de ejecutar con Docker/n8n activo.*
3. **Recuperación tras `error`:**
   - Procedimiento: detener n8n (`docker compose stop`), ejecutar con una consulta nueva para generar `status: "error"`, volver a iniciar n8n (`docker compose up -d --wait`) y re-ejecutar `python processor.py`.
   - Esperado: solo se reintenta la consulta en `error` y pasa a estado final sin repetir las demás.
   - Resultado observado: *Pendiente de ejecutar con Docker/n8n activo.*
4. **Incorporación de consulta con identificador nuevo (`consulta_013`–`consulta_016`):**
   - Esperado: se procesan únicamente las consultas nuevas mientras las 12 previas figuran `[omitida]`.
   - Resultado observado: *Pendiente de ejecutar con Docker/n8n activo.*

---

## 4. Modificación justificada y comparación antes/después (Tarea 5)

### Problema observado en la revisión del workflow (`f15c229` vs. `a668021`)

Al revisar e integrar las dos versiones del workflow presentes en el repositorio (`Centro Horizonte - Consultas.json` de Juliana y `workflow.json` inicial de Luis), se detectaron tres debilidades en `workflow.json` (`f15c229`):

1. **Riesgo de fuente inválida (`"horarios"` / `"fuera_de_alcance"`):** el prompt listaba categorías y fuentes pero no advertía explícitamente que `"horarios"` y `"fuera_de_alcance"` son categorías y **no** fuentes válidas (los horarios pertenecen a `"calendario"`). Si Gemini devolvía `"sources": ["horarios"]` en `consulta_002` o `consulta_007`, `processor.py` lo rechazaría como `error` de contrato.
2. **Ejemplo acoplado a una consulta pública:** el prompt incluía textualmente la consulta `consulta_009` como ejemplo *few-shot*, lo cual puede sesgar artificialmente la evaluación sobre el conjunto público.
3. **Parsing frágil de salida y falta de guarda de `id` en el nodo Code:** `Validar y normalizar` solo limpiaba cercas ```` ```json ````; si Gemini incluía una frase corta antes o después del objeto JSON sin cercas, fallaba `JSON.parse`. Además no verificaba que `request.id` existiera y no estuviera vacío antes de responder.

### Modificación aplicada en `workflow.json`

1. Se incorporó el nodo inicial **`Validar solicitud`** inmediatamente después del Webhook para rechazar solicitudes sin `id` o `question` antes de leer disco o consumir llamadas a Gemini.
2. Se agregó la advertencia explícita en el system prompt: *"Atención: `"horarios"` y `"fuera_de_alcance"` son categorías, NO fuentes válidas (los horarios figuran en la sección `"calendario"`)"*.
3. Se reemplazó el ejemplo literal de `consulta_009` por un ejemplo sintético genérico fuera del inbox.
4. Se reforzó el nodo **`Validar y normalizar`** con extracción de respaldo entre la primera `{` y la última `}`, deduplicación de `sources` y normalización de `sources: null` a `[]` únicamente cuando `status === 'needs_review'` (sin filtrar nombres inválidos, para que Python siga detectando fuentes inexistentes).
5. Se eliminó el archivo duplicado en la raíz para dejar una única versión oficial en `utec_integrador_starter/workflow.json`.

### Comparación antes / después sobre las 12 consultas públicas

> **Procedimiento de evaluación:** correr las 12 consultas públicas sobre una copia limpia contra la versión previa del workflow (`git show f15c229:utec_integrador_starter/workflow.json`) como **Antes (línea de base)** y luego sobre una copia limpia contra la versión actual (`utec_integrador_starter/workflow.json`) como **Después**, conservando cualquier regresión o caso fallido.

| Métrica / Consulta | Antes (`f15c229`) | Después (workflow unificado) | Diferencia / observación |
|---|---|---|---|
| Cumplimiento de contrato JSON (sobre 12) | *Pendiente de corrida real* | *Pendiente de corrida real* | *Pendiente* |
| Aciertos de estado `resolved`/`needs_review` (esperado: 8/4) | *Pendiente de corrida real* | *Pendiente de corrida real* | *Pendiente* |
| Fuentes válidas y pertinentes (especialmente `002`, `007`, `009`–`012`) | *Pendiente de corrida real* | *Pendiente de corrida real* | *Pendiente* |
| Casos fallidos o regresiones observadas | *Pendiente de corrida real* | *Pendiente de corrida real* | *Pendiente* |
| **Decisión final (conservar / descartar)** | — | *Por confirmar con evidencia de la corrida real* | Se conservará si mantiene o mejora el cumplimiento de contrato y calidad en las 12 consultas sin regresiones. |

---

## 5. Limitaciones detectadas

- **Contrato JSON vs. calidad semántica:** `processor.py` garantiza de forma determinista el cumplimiento del contrato de 6 campos (tipos, categorías, fuentes válidas sin duplicados, coherencia entre `status`, `answer` y `reason`), pero **no** puede verificar automáticamente que los hechos redactados en `answer` sean fieles a `knowledge_base.md`. Esa verificación requiere revisión humana contrastada con el documento.
- **No determinismo residual del LLM:** incluso con `temperature: 0.1`, el modelo puede variar redacción o elección de categoría principal en consultas con varios temas (por ejemplo, `consulta_007` entre `horarios` e `inscripciones`).
- **Escalabilidad sin RAG:** enviar la documentación completa funciona bien porque `knowledge_base.md` mide 3049 bytes, pero no escalaría a bases documentales extensas sin una etapa de recuperación.
- **Re-ejecución ante cambios de contenido:** como el identificador es el nombre del archivo y los estados finales no se reprocesan, no se debe editar una consulta ya finalizada conservando el mismo nombre de archivo; para una consulta nueva debe usarse un identificador nuevo.
