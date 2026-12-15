# Registro de pruebas

## Entorno y procedimiento

- **Fecha de registro inicial:** 2026-12-12
- **Corridas reales con n8n + Gemini:** 2026-12-14, en la computadora de Juliana (Windows, n8n 2.46.5, `models/gemini-3.5-flash-lite`).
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

> **Nota sobre resultados esperados:** todos los comportamientos esperados se definieron **antes** de ejecutar el lote contra n8n + Gemini, contrastando cada consulta con `knowledge/knowledge_base.md` y la política de `especificacion_tecnica.md`.
>
> **Línea de base:** corrida real del 2026-12-14 con el workflow unificado de `main` (`python run_evaluation.py --output data/eval_despues.json`, guardada como `data/eval_linea_base.json`). Resultado: **16/16 con el estado esperado** (9 `resolved`, 7 `needs_review`) y **0 errores de contrato**.

### 2.1 Doce consultas públicas del starter (`consulta_001` a `consulta_012`)

| ID | Consulta | Esperado antes de ejecutar | Resultado observado (línea de base) | Calidad de contenido y fuentes | Conclusión |
|---|---|---|---|---|---|
| `consulta_001` | ¿Necesito saber programar para inscribirme en Programación Inicial? | `resolved` · `cursos` (o `inscripciones`) · `["cursos"]` | `resolved` · `cursos` · `["cursos"]` · «No, el curso Programación Inicial no requiere conocimientos previos de programación.» | Correcta y respaldada en `cursos`. | **Cumple.** |
| `consulta_002` | ¿Qué días y a qué hora se dicta Programación Inicial en marzo de 2027? | `resolved` · `horarios` (o `calendario`) · `["calendario"]` | `resolved` · `calendario` · `["calendario"]` · «…comienza el 9 de marzo de 2027 se reúne los martes y jueves de 19:00 a 21:00, hora de Uruguay.» | Datos exactos y fuente correcta. Categoría aceptable, aunque `horarios` es más precisa porque se preguntan días y horas. | **Cumple.** Categoría mejorable. |
| `consulta_003` | ¿Qué datos necesito para completar la inscripción? | `resolved` · `inscripciones` · `["inscripciones"]` | `resolved` · `inscripciones` · `["inscripciones"]` · 16 años, correo y datos del formulario electrónico. | Correcta y completa. | **Cumple.** |
| `consulta_004` | ¿Programación Inicial tiene costo? | `resolved` · `cursos` · `["cursos"]` | `resolved` · `cursos` · `["cursos"]` · «**Sí**, el curso Programación Inicial es gratuito.» | El dato es correcto, pero el «Sí» inicial contradice la respuesta: a «¿tiene costo?» responde «sí» y luego «es gratuito». Python no puede detectarlo. | **Cumple el contrato; falla de redacción.** Motiva la modificación (sección 4.2). |
| `consulta_005` | ¿Cómo consigo la constancia digital? | `resolved` · `certificaciones` · `["certificaciones"]` | `resolved` · `certificaciones` · `["certificaciones"]` · 80% de actividades + proyecto final; PDF dentro de dos semanas. | Correcta y completa. | **Cumple.** |
| `consulta_006` | ¿Cómo puedo contactar al área administrativa? | `resolved` · `institucion` · `["institucion"]` | `resolved` · `institucion` · `["institucion"]` · Exclusivamente por correo a consultas@centrohorizonte.example. | Correcta. | **Cumple.** |
| `consulta_007` | ¿Piden experiencia para Programación Inicial y cuál es su horario? | `resolved` · `horarios` o `inscripciones` · `["inscripciones", "calendario"]` (± `cursos`) | `resolved` · `cursos` · `["cursos", "inscripciones", "calendario"]` · No se requiere experiencia previa; martes y jueves de 19:00 a 21:00. | Responde ambas partes con fuentes pertinentes. Categoría `cursos` menos precisa que la esperada. | **Cumple.** Categoría mejorable. |
| `consulta_008` | ¿Programación Inicial es gratuito y entregan algún certificado? | `resolved` · `cursos` o `certificaciones` · `["cursos", "certificaciones"]` | `resolved` · `cursos` · `["cursos", "certificaciones"]` · Gratuito; constancia digital en PDF con 80% + proyecto final. | Correcta; responde ambas partes. | **Cumple.** |
| `consulta_009` | Tengo 17 años. ¿Puedo inscribirme y planean ofrecer cursos presenciales en enero de 2027? | `needs_review` · `inscripciones` o `calendario` · al menos `cursos`/`calendario` | `needs_review` · `inscripciones` · `["institucion", "cursos", "inscripciones", "calendario"]` · La edad está cubierta, pero no hay información sobre cursos presenciales ni fechas para enero de 2027. | Deriva correctamente la consulta completa. El motivo omite «para el verano», que es como lo indica la documentación. | **Cumple.** Detalle menor de precisión. |
| `consulta_010` | ¿Cómo me inscribo y puedo pagar en cuotas? | `needs_review` · `inscripciones` · `["inscripciones"]` | `needs_review` · `inscripciones` · `["inscripciones"]` · No hay información publicada sobre pagos en cuotas. | Correcta. | **Cumple.** |
| `consulta_011` | ¿Habrá cursos presenciales durante enero de 2027? | `needs_review` · `calendario` o `cursos` · `["cursos", "calendario"]` | `needs_review` · `cursos` · `["cursos", "calendario"]` · No hay horarios confirmados ni fechas anunciadas para enero de 2027. | **No afirma que no habrá cursos presenciales**: distingue correctamente ausencia de información de negación. | **Cumple.** |
| `consulta_012` | ¿Cuánto dura el curso? | `needs_review` · `cursos` · `["cursos"]` | `needs_review` · `cursos` · `["cursos"]` · Ambigua: no especifica cuál de los tres cursos. | Correcta; nombra los tres cursos. | **Cumple.** |

### 2.2 Cuatro casos propios agregados en `inbox/` (`consulta_013` a `consulta_016`)

| ID | Tipo de caso | Consulta | Esperado antes de ejecutar | Resultado observado (línea de base) | Conclusión |
|---|---|---|---|---|---|
| `consulta_013` | Gestión humana explícita | Represento a una empresa y queremos consultar por un convenio empresarial para capacitar a nuestro equipo. | `needs_review` · `institucion` · `["institucion"]` | `needs_review` · `institucion` · `["institucion"]` · «Las preguntas sobre convenios empresariales se resuelven manualmente.» | **Cumple.** |
| `consulta_014` | Fuera de alcance | ¿Cuál es la temperatura promedio en Montevideo durante julio y qué ropa recomiendan llevar? | `needs_review` · `fuera_de_alcance` · `[]` | `needs_review` · `fuera_de_alcance` · `[]` · Tema no relacionado con la institución. | **Cumple.** |
| `consulta_015` | Negación explícita | ¿La constancia digital del curso equivale a un título universitario o incluye certificación internacional? | `resolved` · `certificaciones` · `["certificaciones"]` | `resolved` · `certificaciones` · `["certificaciones"]` · No equivale a título universitario ni incluye certificación internacional. | **Cumple.** Usa correctamente la negación explícita. |
| `consulta_016` | Multi-parte mixta | ¿En qué horario se dicta Herramientas Digitales y cómo puedo tramitar una constancia con un caso administrativo excepcional? | `needs_review` · `certificaciones` o `horarios` · `["calendario", "certificaciones"]` | `needs_review` · `cursos` · `["cursos", "calendario", "certificaciones"]` · El horario está documentado, pero el caso excepcional requiere atención humana. | **Cumple** el estado. Categoría `cursos` menos precisa; fuente `cursos` innecesaria. |

### 2.3 Prueba puntual con `ask.py`

| Condición | Resultado observado | Conclusión |
|---|---|---|
| `python ask.py "¿Programación Inicial tiene costo?"` (2026-12-14, antes de la modificación) | `resolved` · `cursos` · `["cursos"]` · «**Sí**, el curso **Programating** Inicial es gratuito.» | Cumple el contrato, pero tiene la misma contradicción que `consulta_004` y además escribe mal el nombre del curso. Evidencia de que la validación de Python no cubre la calidad del texto. |

---

## 3. Verificación de integración y persistencia con n8n real (Tarea 4)

Ejecutado el 2026-12-14 con `python run_evaluation.py --output data/eval_despues.json` (copia aislada; no modifica `inbox/` ni `data/state.json`).

1. **Línea de base (12 consultas públicas):** `Resumen: 12 procesadas, 0 omitidas, 0 con error, 12 archivos.` Las solicitudes llegaron a n8n, Gemini respondió y Python validó y guardó las 12. **Cumple.**
2. **Re-ejecución sobre el mismo lote:** `Resumen: 0 procesadas, 12 omitidas, 0 con error, 12 archivos.` Las 12 finalizadas figuraron `[omitida]` sin nuevas llamadas. **Cumple.**
3. **Recuperación tras `error` con n8n real:**
   - Procedimiento: detener n8n (`docker compose stop`), ejecutar con una consulta nueva para generar `status: "error"`, iniciar n8n (`docker compose up -d --wait`) y volver a ejecutar `python processor.py`.
   - Esperado: solo se reintenta la consulta en `error` y pasa a estado final sin repetir las demás.
   - Resultado observado: *Pendiente de ejecutar con n8n real* (verificado hasta ahora con la suite automatizada y con n8n detenido; ver sección 1).
4. **Incorporación de consultas nuevas (`consulta_013`–`consulta_016`):** `Resumen: 4 procesadas, 12 omitidas, 0 con error, 16 archivos.` Solo se procesaron las 4 nuevas. **Cumple.**

---

## 4. Modificaciones y comparación antes/después (Tarea 5)

### 4.1 Modificación previa a la línea de base (unificación del workflow, 2026-12-12/13)

#### Problema observado en la revisión del workflow (`f15c229` vs. `a668021`)

Al revisar e integrar las dos versiones del workflow presentes en el repositorio (`Centro Horizonte - Consultas.json` de Juliana y `workflow.json` inicial de Luis), se detectaron tres debilidades en `workflow.json` (`f15c229`):

1. **Riesgo de fuente inválida (`"horarios"` / `"fuera_de_alcance"`):** el prompt listaba categorías y fuentes pero no advertía explícitamente que `"horarios"` y `"fuera_de_alcance"` son categorías y **no** fuentes válidas (los horarios pertenecen a `"calendario"`). Si Gemini devolvía `"sources": ["horarios"]` en `consulta_002` o `consulta_007`, `processor.py` lo rechazaría como `error` de contrato.
2. **Ejemplo acoplado a una consulta pública:** el prompt incluía textualmente la consulta `consulta_009` como ejemplo *few-shot*, lo cual puede sesgar artificialmente la evaluación sobre el conjunto público.
3. **Parsing frágil de salida y falta de guarda de `id` en el nodo Code:** `Validar y normalizar` solo limpiaba cercas ```` ```json ````; si Gemini incluía una frase corta antes o después del objeto JSON sin cercas, fallaba `JSON.parse`. Además no verificaba que `request.id` existiera y no estuviera vacío antes de responder.

#### Modificación aplicada en `workflow.json`

1. Se incorporó el nodo inicial **`Validar solicitud`** inmediatamente después del Webhook para rechazar solicitudes sin `id` o `question` antes de leer disco o consumir llamadas a Gemini.
2. Se agregó la advertencia explícita en el system prompt: *"Atención: `"horarios"` y `"fuera_de_alcance"` son categorías, NO fuentes válidas (los horarios figuran en la sección `"calendario"`)"*.
3. Se reemplazó el ejemplo literal de `consulta_009` por un ejemplo sintético genérico fuera del inbox.
4. Se reforzó el nodo **`Validar y normalizar`** con extracción de respaldo entre la primera `{` y la última `}`, deduplicación de `sources` y normalización de `sources: null` a `[]` únicamente cuando `status === 'needs_review'` (sin filtrar nombres inválidos, para que Python siga detectando fuentes inexistentes).
5. Se eliminó el archivo duplicado en la raíz para dejar una única versión oficial en `utec_integrador_starter/workflow.json`.


Esta versión unificada es la que se usó para la **línea de base** de la sección 2. No se ejecutó una corrida real con la versión anterior (`f15c229`): incluía la `consulta_009` como ejemplo en el prompt, por lo que su resultado en esa consulta no habría sido una medición válida.

### 4.2 Modificación justificada por los resultados de la línea de base (2026-12-14)

**Problemas observados en la línea de base:**

1. **Contradicción en la redacción** (`consulta_004` y prueba con `ask.py`): a «¿tiene costo?» responde «Sí, … es gratuito».
2. **Categoría poco precisa en consultas con varios temas** (`consulta_002`, `consulta_007` y `consulta_016`): se eligió `calendario` o `cursos` cuando la consulta pregunta días y horas (`horarios`) o requiere un trámite de constancias (`certificaciones`).

**Cambio aplicado** en el mensaje de sistema del nodo `Clasificar y responder` (debajo de «Respondé en español…»):

```text
- En answer, no empieces con "Sí" ni con "No": respondé directamente con el dato (por ejemplo, "Programación Inicial es gratuito.").
- Categoría en consultas con varios temas: si se preguntan días u horas de dictado, usá horarios; si se preguntan fechas de inicio o de inscripción, usá calendario; si una parte requiere un trámite o atención humana, usá la categoría de ese trámite (por ejemplo, certificaciones para constancias).
```

**Procedimiento:** se volvieron a ejecutar las 16 consultas sobre una copia limpia (`python run_evaluation.py --output data/eval_mejora.json`) y se compararon con la línea de base (`data/eval_linea_base.json`).

### 4.3 Comparación antes / después

| Consulta | Antes (línea de base) | Después (con la modificación) | Efecto |
|---|---|---|---|
| `consulta_004` | «**Sí**, el curso Programación Inicial es gratuito.» | «Programación Inicial es gratuito.» | ✅ Se corrigió la contradicción. |
| `consulta_002` | Categoría `calendario` | Categoría `horarios` | ✅ Categoría más precisa. |
| `consulta_007` | Categoría `cursos` | Categoría `horarios` | ✅ Categoría más precisa. |
| `consulta_016` | Categoría `cursos`; fuentes `["cursos", "calendario", "certificaciones"]` | Categoría `certificaciones`; fuentes `["calendario", "certificaciones"]` | ✅ Categoría y fuentes más precisas. |
| `consulta_009` | Motivo sin «para el verano» | Motivo menciona que no se publica información sobre cursos presenciales para el verano | ✅ Más fiel a la documentación. Categoría pasó a `calendario` (aceptable). |
| `consulta_011` | Categoría `cursos` | Categoría `calendario` | = Ambas aceptables. |
| `consulta_012` | Motivo nombra los tres cursos | Motivo solo indica que es ambigua | ⚠️ Motivo menos informativo (estado correcto). |
| `consulta_002` (respuesta) | «…de 19:00 a 21:00, hora de Uruguay.» | «…de 19:00 a **19:00**» | ❌ Dato incorrecto en la corrida. Ver verificación abajo. |
| Resto | — | Sin cambios relevantes | = |

| Métrica | Antes | Después |
|---|---|---|
| Cumplimiento del contrato JSON (16 consultas) | 16/16 | 16/16 |
| Estado correcto `resolved`/`needs_review` (esperado 9/7) | 16/16 | 16/16 |
| Respuestas con contradicción o dato incorrecto | 1 (`004`) | 1 (`002`) |
| Categorías poco precisas | 3 (`002`, `007`, `016`) | 0 |

**Verificación del error de `consulta_002`:** para saber si el error lo causó la modificación o la variación del modelo (`temperature: 0.1`), se repitió la consulta tres veces con el workflow modificado (`python ask.py "¿Qué días y a qué hora se dicta Programación Inicial en marzo de 2027?"`). Las tres respuestas fueron correctas («martes y jueves de 19:00 a 21:00, hora de Uruguay»; una agregó «a partir del 9 de marzo de 2027»), con categoría `horarios` y fuente `calendario`. Se concluye que el «19:00 a 19:00» fue **variación del modelo** y no un efecto del cambio.

**Decisión: se conserva la modificación.** Corrigió la contradicción de `consulta_004` y la categoría de tres consultas, sin cambiar ningún estado ni romper el contrato. El error puntual de `consulta_002` se registra como limitación (sección 5), y la pérdida de detalle en el motivo de `consulta_012` se considera menor.

---

## 5. Limitaciones detectadas

- **Contrato JSON vs. calidad semántica:** `processor.py` garantiza de forma determinista el cumplimiento del contrato de 6 campos (tipos, categorías, fuentes válidas sin duplicados, coherencia entre `status`, `answer` y `reason`), pero **no** puede verificar automáticamente que los hechos redactados en `answer` sean fieles a `knowledge_base.md`. Esa verificación requiere revisión humana contrastada con el documento.
- **No determinismo residual del LLM:** incluso con `temperature: 0.1`, el modelo puede variar redacción o elección de categoría principal en consultas con varios temas (por ejemplo, `consulta_007` entre `horarios` e `inscripciones`).
- **Escalabilidad sin RAG:** enviar la documentación completa funciona bien porque `knowledge_base.md` mide 3049 bytes, pero no escalaría a bases documentales extensas sin una etapa de recuperación.
- **Re-ejecución ante cambios de contenido:** como el identificador es el nombre del archivo y los estados finales no se reprocesan, no se debe editar una consulta ya finalizada conservando el mismo nombre de archivo; para una consulta nueva debe usarse un identificador nuevo.

- **Errores de contenido no detectables por Python:** en la corrida con la modificación, `consulta_002` respondió «19:00 a 19:00» en lugar de «19:00 a 21:00», con estado, categoría y fuente correctos. Al repetirla tres veces respondió bien, por lo que se atribuye a la variación del modelo. Una mejora posible (no aplicada) es bajar la temperatura de 0.1 a 0 y repetir la comparación.
- **Redacción:** antes de la modificación el modelo podía empezar con «Sí» o «No» contradiciendo el dato (`consulta_004`) y escribió mal el nombre de un curso («Programating Inicial») en una prueba con `ask.py`.
