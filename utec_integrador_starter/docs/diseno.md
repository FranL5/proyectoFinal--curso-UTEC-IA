# Diseño de la solución

## Problema y alcance

El Centro Horizonte recibe consultas en archivos de texto. El sistema debe responder cada consulta **solo con la documentación institucional** (`knowledge/knowledge_base.md`) o derivarla a revisión humana, y guardar el resultado para no volver a procesarla.

Límites:
- La única fuente de información es la documentación (cinco secciones: institucion, cursos, inscripciones, calendario y certificaciones).
- El sistema no envía respuestas a las personas: el resultado queda guardado en un archivo de estado.
- Python controla que la respuesta tenga el formato correcto, pero no puede saber si es verdadera; eso se revisa en las pruebas comparando con la documentación.

## Recorrido de una consulta

```mermaid
flowchart LR
    A["inbox/consulta_001.txt"] --> B["Python: lee la consulta"]
    B --> C{"¿Ya está resuelta o derivada?"}
    C -- sí --> Z["Se omite"]
    C -- no --> D["Python envía id y pregunta a n8n"]
    D --> E["n8n: lee knowledge_base.md"]
    E --> F["n8n: arma el prompt con la documentación y la consulta"]
    F --> G["Gemini: clasifica y responde o deriva"]
    G --> H["n8n: devuelve el JSON"]
    H --> I["Python: valida el JSON"]
    I --> J["Python: guarda el resultado en el archivo de estado"]
```

1. Python lee cada archivo `.txt` de `inbox/`. El identificador es el nombre sin extensión (`consulta_001`).
2. Si la consulta ya está en estado `resolved` o `needs_review`, no se vuelve a enviar.
3. Python envía `{"id", "question"}` al Webhook de n8n.
4. n8n lee la documentación completa y arma el prompt con la política de respuesta.
5. Gemini decide la categoría y el estado, responde o explica por qué deriva, e indica las fuentes.
6. n8n devuelve el JSON del contrato.
7. Python comprueba que el JSON cumpla el contrato y guarda el resultado. Si algo falla, guarda `error`.

## Responsabilidades de cada componente

| Componente | Responsabilidad |
|---|---|
| **Python** | Leer las consultas, decidir cuáles enviar, enviarlas a n8n, validar el JSON recibido, guardar el estado y registrar los errores técnicos. |
| **n8n** | Recibir la consulta por el Webhook, leer la documentación, construir el prompt, llamar a Gemini y devolver el JSON del contrato. |
| **Gemini** | Interpretar la consulta, elegir la categoría, decidir si se responde o se deriva, redactar la respuesta o el motivo e indicar las fuentes. |

## Política de estados

| Situación | Estado | Cómo se trata |
|---|---|---|
| La consulta se responde con la documentación | `resolved` | Respuesta con hechos explícitos de la documentación, `reason` en null y al menos una fuente. Una negación explícita (por ejemplo, «no se ofrece certificación internacional») también permite responder. |
| La consulta es ambigua o falta información | `needs_review` | `answer` en null y `reason` explica qué falta o qué es ambiguo. «No hay información publicada» no significa que algo no exista. Ejemplo: «¿Cuánto dura el curso?» es ambigua porque hay tres cursos con duraciones distintas. |
| Varias preguntas y solo algunas se pueden responder | `needs_review` | Se deriva toda la consulta y `reason` indica qué parte no se puede responder. Ejemplo: la consulta 009 (la edad sí está documentada, los cursos presenciales en enero no). |
| La consulta está fuera de alcance o la documentación indica que la resuelve una persona | `needs_review` | Por ejemplo, convenios empresariales. Si no tiene relación con la documentación, categoría `fuera_de_alcance` y sin fuentes. |
| Fallo técnico (n8n apagado, respuesta inválida, consulta vacía) | `error` | Lo registra Python, no Gemini. Se guarda el motivo y la marca temporal (`updated_at`), se conservan los demás resultados y se reintenta en la próxima ejecución manual (un solo intento por corrida, sin ciclo de reintentos ilimitado). |

## Análisis de las consultas públicas y criterio en consultas multi-tema

| Consulta | Estado esperado | Motivo |
|---|---|---|
| 001 a 008 | `resolved` | Todas las partes tienen respuesta explícita en la documentación. |
| 009 | `needs_review` | No hay información sobre cursos presenciales en enero de 2027. |
| 010 | `needs_review` | No hay información publicada sobre pagos en cuotas. |
| 011 | `needs_review` | Pregunta por una disponibilidad futura sin información. |
| 012 | `needs_review` | Es ambigua: no indica a qué curso se refiere. |

### Criterio de elección de categoría principal en consultas con varios temas

Tal como solicita la especificación técnica, cuando una consulta abarca más de un tema aplicamos un criterio consistente en dos reglas:

1. **Si la consulta es `resolved`:** se elige como `category` el eje que motiva la acción principal del consultante, asegurando que `answer` responda **todas** las partes y que `sources` cite **todas** las secciones utilizadas:
   - `consulta_007` (*experiencia + horario*): se aceptan como principales razonables `horarios` o `inscripciones`, citando `["inscripciones", "calendario"]`.
   - `consulta_008` (*gratuidad + certificado*): se aceptan `cursos` o `certificaciones`, citando `["cursos", "certificaciones"]`.
2. **Si la consulta es `needs_review`:** se prioriza el tema del trámite consultado o el de la parte que origina la derivación, explicando en `reason` exactamente qué parte no puede resolverse:
   - `consulta_009` (*17 años + cursos presenciales en enero 2027*): `inscripciones` o `calendario` (con fuentes de respaldo `inscripciones`/`cursos`/`calendario`).
   - `consulta_010` (*cómo inscribirse + pago en cuotas*): `inscripciones` (ambas preguntas pertenecen a la sección `inscripciones`).
   - `consulta_016` (*horario de Herramientas Digitales + caso excepcional de constancia*): `certificaciones` (la parte que exige atención humana motiva la derivación) u `horarios`, citando `["calendario", "certificaciones"]`.

## Diseño del workflow de n8n y del prompt

El workflow oficial se encuentra en `workflow.json` y se compone de 9 nodos (8 funcionales —incluido el subnodo del modelo Gemini— más una nota de uso):

1. **Webhook** (`POST /webhook/consultas`, `responseMode: responseNode`): recibe `{"id", "question"}` desde Python en la URL de producción.
2. **Validar solicitud** (`code`): comprueba al inicio que `id` y `question` sean cadenas no vacías antes de leer disco o consumir llamadas a la API de Gemini (útil ante invocaciones directas al Webhook fuera de `processor.py`).
3. **Leer base de conocimiento** (`readWriteFile`): lee `/files/knowledge/knowledge_base.md`, montado en modo solo lectura desde `./knowledge` en `compose.yaml` (`N8N_RESTRICT_FILE_ACCESS_TO: /files/knowledge`).
4. **Extraer texto** (`extractFromFile`): extrae el contenido Markdown del binario a la clave `knowledge`.
5. **Clasificar y responder** (`chainLlm`) conectado a **Google Gemini Chat Model** (`models/gemini-3.5-flash-lite`, `temperature: 0.1`, `maxOutputTokens: 2048`): envía el mensaje de sistema con la política completa y el mensaje de usuario con `id`, `question` y el documento completo.
6. **Validar y normalizar** (`code`): elimina cercas ```` ```json ```` (con extracción de respaldo entre la primera `{` y la última `}` si hubiera texto alrededor), parsea el JSON, fuerza `id` desde `Validar solicitud`, elimina duplicados en `sources` (y convierte `sources: null` a `[]` únicamente cuando `status === 'needs_review'`, sin filtrar nombres inválidos para no ocultar errores del modelo) y conserva las seis claves del contrato.
7. **Respond to Webhook**: devuelve el objeto JSON al cliente HTTP.

### Principales decisiones del prompt y del workflow

- **Base completa sin RAG:** `knowledge_base.md` ocupa 3049 bytes, por lo que inyectarla íntegra garantiza que Gemini vea todas las secciones y reduce la complejidad.
- **Temperatura baja (`0.1`):** prioriza consistencia de clasificación y formato JSON por sobre creatividad.
- **Separación explícita entre categorías y fuentes:** el prompt advierte expresamente que `horarios` y `fuera_de_alcance` son categorías válidas pero **no** fuentes (`horarios` se respalda con la sección `calendario`).
- **Ejemplo genérico fuera del inbox:** para ilustrar consultas multi-parte se usa un ejemplo sintético ajeno a `consulta_001`–`consulta_012`, evitando sobreajustar el prompt al conjunto público de evaluación.
- **Validación estricta en Python, no ocultamiento en n8n:** el nodo `Validar y normalizar` limpia formato y fija el `id`, pero deja que `processor.py` valide categorías, fuentes permitidas, duplicados y coherencia `answer`/`reason`. Así cualquier desvío del modelo queda visible como `error` técnico en lugar de enmascararse silenciosamente.
- **Unificación de workflows:** durante el desarrollo coexistieron dos variantes (`Centro Horizonte - Consultas.json` con `responseMode: lastNode` y `workflow.json` con `Respond to Webhook`). Se unificaron en `workflow.json` conservando la respuesta explícita con `Respond to Webhook`, el mensaje de sistema en LangChain y sumando las mejoras de prompt (advertencia de fuentes) y extracción robusta de JSON de la primera versión.
- **Redacción y categoría (modificación del 14/12):** el prompt indica no empezar la respuesta con «Sí» o «No», porque generaba contradicciones como «Sí, es gratuito» ante «¿tiene costo?», y da una regla para elegir la categoría en consultas con varios temas: `horarios` para días y horas, `calendario` para fechas y la categoría del trámite cuando una parte requiere atención humana. Se mantuvo tras compararla con la línea de base (ver `pruebas.md`, sección 4).

## Diseño del procesador Python y utilidades

- **`processor.py`:** carga `config.json` (resolviendo rutas relativas respecto al archivo de configuración), procesa `inbox/*.txt` ordenados alfabéticamente, omite estados finales (`resolved`, `needs_review`), marca archivos vacíos o ilegibles como `error` sin llamar al Webhook, invoca `call_n8n` de `http_client.py` y aplica validación estricta en `validate_response`.
- **Persistencia atómica y protección contra corrupción:** escribe en `<state_file>.tmp`, ejecuta `flush()` + `os.fsync()` y reemplaza atómicamente con `os.replace()`. Si `state.json` existe pero está corrupto o no es un diccionario JSON válido, aborta con código de salida `3` y mensaje visible en `stderr` sin sobrescribir el archivo.
- **Códigos de salida:** `0` (sin errores), `1` (al menos una consulta terminó en `error`), `2` (error de configuración o carpeta `inbox` inexistente), `3` (error de estado corrupto o no persistible), `130` (interrupción manual).
- **`ask.py`:** herramienta auxiliar de consulta puntual o interactiva contra el Webhook sin crear archivos ni modificar `data/state.json`, documentada en `docs/uso_ask.md`.

## Alternativas evaluadas y trade-offs

| Decisión adoptada | Alternativa descartada | Por qué se eligió (evidencia / criterio) | Costo o límite asumido |
|---|---|---|---|
| **Inyectar `knowledge_base.md` completo en el prompt** | Implementar RAG con fragmentos (*chunking* + *embeddings*) | El documento completo pesa solo 3049 bytes (5 párrafos). Enviarlo entero evita perder contexto entre secciones en consultas multi-parte (`007`–`010`, `016`) y no suma infraestructura innecesaria. | No escala si la base documental crece a decenas o cientos de páginas. |
| **Validación estricta del contrato en Python (`validate_response`)** | Filtrar o corregir silenciosamente valores inválidos dentro de n8n | Si Gemini inventa una fuente como `"horarios"` o deja `resolved` sin fuentes, ocultarlo en n8n disfraza un defecto del prompt. Que Python lo marque como `error` permite detectarlo y auditarlo. | Cualquier desvío formal del modelo requiere una segunda ejecución para reintentarse. |
| **Un único intento por corrida (reintento en la corrida siguiente)** | Bucle automático de `N` reintentos inmediatos dentro de `processor.py` | Cumple la regla de no implementar ciclos ilimitados, evita agotar la cuota gratuita de Gemini ante una caída o error de configuración y mantiene corridas predecibles. | Para recuperar un `error` transitorio hay que volver a ejecutar `python processor.py`. |
| **Persistencia atómica (`.tmp` + `fsync` + `os.replace`) y aborto con código `3` si `state.json` está corrupto** | Sobrescribir directamente `state.json` o reiniciarlo a `{}` si falla `json.loads` | Evita dejar un JSON truncado ante un corte de ejecución y cumple el requisito explícito de no sobrescribir silenciosamente estados dañados. | Si el archivo se daña manualmente, el operador debe repararlo o eliminarlo de forma explícita. |
| **Temperatura baja (`0.1`) y mensaje de sistema dedicado** | Temperatura estándar (`0.7`–`1.0`) y prompt libre sin estructura | Reduce variabilidad entre corridas, mejora la adherencia al esquema JSON de 6 claves y estabiliza la frontera `resolved` vs. `needs_review`. | Respuestas con redacción más uniforme y menos flexible. |
| **Ejemplo *few-shot* sintético fuera del `inbox/`** | Incluir `consulta_009` literal dentro del prompt | Ilustra cómo derivar consultas multi-parte sin sobreajustar (*overfitting*) el prompt a una de las 12 consultas públicas evaluadas. | Requiere verificar con pruebas reales que la regla generalice igual de bien sobre `009` y `010`. |
| **Utilidades separadas (`processor.py`, `ask.py`, `run_evaluation.py`)** | Mezclar banderas de prueba ad-hoc y evaluación dentro de `processor.py` | Mantiene `processor.py` enfocado únicamente en el flujo productivo de lotes y persistencia, facilitando su lectura y testeo unitario. | Dos scripts auxiliares adicionales que documentar en el repositorio. |

## Organización del trabajo

Ver la distribución de tareas, historial de sesiones y acuerdos en la [bitácora](bitacora.md), y las evidencias de verificación en el [registro de pruebas](pruebas.md).

## Mejoras posibles (no implementadas)

- **Caché de la base de conocimiento:** guardar el texto de `knowledge_base.md` en la memoria del workflow (`$getWorkflowStaticData`) para no leerlo en cada consulta. No se implementó porque el archivo es pequeño (3 KB) y lo que más demora es la llamada a Gemini; 
- **Temperatura 0:** podría reducir errores puntuales como el «19:00 a 19:00» observado en `consulta_002`; habría que repetir la comparación para confirmarlo.