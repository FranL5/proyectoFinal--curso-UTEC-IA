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
| Fallo técnico (n8n apagado, respuesta inválida, consulta vacía) | `error` | Lo registra Python, no Gemini. Se guarda el motivo, se conservan los demás resultados y se reintenta en la próxima ejecución, con un máximo de intentos. |

## Análisis de las consultas públicas

| Consulta | Estado esperado | Motivo |
|---|---|---|
| 001 a 008 | `resolved` | Todas las partes tienen respuesta explícita en la documentación. |
| 009 | `needs_review` | No hay información sobre cursos presenciales en enero de 2027. |
| 010 | `needs_review` | No hay información publicada sobre pagos en cuotas. |
| 011 | `needs_review` | Pregunta por una disponibilidad futura sin información. |
| 012 | `needs_review` | Es ambigua: no indica a qué curso se refiere. |

## Decisiones

- Se envía **la documentación completa** a Gemini porque es corta y así no se pierde información importante.
- Python valida el JSON de forma estricta: si no cumple el contrato, se registra como `error`.
- Los errores se reintentan en ejecuciones posteriores con un límite de intentos, para no reintentar indefinidamente.
- Si el archivo de estado está dañado, el programa avisa y no lo sobrescribe.

## Organización del trabajo

Ver la distribución de tareas y los acuerdos en la [bitácora](bitacora.md).