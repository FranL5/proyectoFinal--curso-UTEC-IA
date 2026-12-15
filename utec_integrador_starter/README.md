# Sistema Inteligente de Gestión de Consultas — Centro Horizonte

Solución del equipo para procesar consultas institucionales del **Centro Horizonte** (institución educativa ficticia) combinando un procesador en Python (`processor.py`), un workflow en n8n (`workflow.json`) y Google Gemini (`models/gemini-3.5-flash-lite`) usando únicamente la documentación en `knowledge/knowledge_base.md`.

## Integrantes

- **Juliana Méndez** — Entorno, diseño inicial, primer workflow de n8n y prompt; corridas reales con n8n + Gemini y mejora del prompt.
- **Luis Noya** — Procesador Python, pruebas automáticas, `ask.py`, versión base del workflow final y material de defensa.
- **Francisco Lema** — Integración y unificación del workflow, casos propios, `run_evaluation.py` y documentación.
- **Todo el equipo** — Diseño de la solución, presentación y defensa.

## Cómo funciona el sistema

```text
inbox/consulta_XXX.txt ──▶ processor.py (Python) ──▶ POST /webhook/consultas (n8n)
                                  ▲                               │
                                  │                               ▼
                       JSON (6 campos validados) ◀── Gemini + knowledge_base.md
                                  │
                                  ▼
                           data/state.json (persistencia atómica)
```

1. `processor.py` recorre `inbox/*.txt` ordenados por nombre (`consulta_001.txt` → id `consulta_001`).
2. Si el `id` ya tiene estado final (`resolved` o `needs_review`) en `data/state.json`, se omite sin llamar a n8n.
3. Si el archivo está vacío o ilegible, registra `status: "error"` sin invocar el Webhook.
4. Envía `{"id", "question"}` al Webhook de n8n mediante `http_client.py` (`call_n8n`).
5. n8n lee `/files/knowledge/knowledge_base.md` (montado en solo lectura), consulta a Gemini con la política de respuesta y devuelve el objeto JSON de 6 campos (`id`, `category`, `status`, `answer`, `reason`, `sources`).
6. Python valida estrictamente el contrato en `validate_response` y guarda el resultado de forma atómica (`.tmp` + `fsync` + `os.replace`). Si hay error de red, HTTP o contrato, guarda `status: "error"` y reintenta en la siguiente ejecución manual.

## Estructura del proyecto

| Archivo o carpeta | Función |
|---|---|
| `processor.py` | Procesador principal de lotes, validación estricta del contrato y persistencia atómica |
| `http_client.py` | Transporte HTTP (`call_n8n`) hacia el Webhook de n8n |
| `ask.py` | Herramienta de consulta puntual o interactiva sin modificar `data/state.json` ([guía](docs/uso_ask.md)) |
| `run_evaluation.py` | Reproduce en copia aislada las 12 públicas, la prueba de persistencia y los 4 casos propios |
| `workflow.json` | Workflow oficial de n8n (incluye prompt y normalización de salida, sin claves) |
| `compose.yaml` | Instancia local de n8n `2.46.5` con volumen persistente y `knowledge/` montado en solo lectura |
| `config.example.json` | Plantilla de configuración local (copiar a `config.json`, ignorado por Git) |
| `knowledge/knowledge_base.md` | Base de conocimiento institucional con 5 fuentes citables |
| `inbox/consulta_*.txt` | 12 consultas públicas (`001`–`012`) + 4 casos propios (`013`–`016`) |
| `tests/` | Suite de 29 pruebas unitarias (`test_processor.py`) y Webhook simulado (`mock_webhook.py`) |
| `docs/diseno.md` | Diseño de la solución, responsabilidades, workflow, prompt y decisiones |
| `docs/bitacora.md` | Integrantes, acuerdos y registro cronológico de sesiones y uso de IA |
| `docs/pruebas.md` | Pruebas técnicas, esperados previos, resultados y comparación antes/después |
| `presentacion/README.md` | Diapositivas, reparto de la presentación, guion de la demostración y preguntas frecuentes ([diapositivas](presentacion/Sistema Inteligente de Gestion de Consultas.pdf) · [PDF de apoyo](pdf/defensa.pdf)) |

## Reproducción desde una copia limpia

### 1. Requisitos previos

- Python 3.11 o posterior (`python --version`).
- Docker iniciado con Compose v2 o posterior (`docker compose version`).
- Clave individual de Google Gemini API desde [Google AI Studio](https://aistudio.google.com/apikey) (nunca guardarla en el repositorio).

Para detalles de diagnóstico del entorno, consultar la [guía de inicio](guia_de_inicio.md).

### 2. Iniciar n8n e importar el workflow

Desde `utec_integrador_starter/`:

```powershell
docker compose up -d --wait
docker compose ps
docker compose exec n8n n8n --version
docker compose exec n8n ls -l /files/knowledge/knowledge_base.md
```

Luego en [http://localhost:5678](http://localhost:5678):

1. Crear la cuenta local de n8n y agregar una credencial **Google Gemini (PaLM) Api** con tu clave.
2. Importar `workflow.json` (*Import from File*).
3. Abrir el nodo **Google Gemini Chat Model** y seleccionar tu credencial de Gemini.
4. Activar/publicar el workflow para habilitar la URL de producción `POST http://127.0.0.1:5678/webhook/consultas`.

### 3. Configurar y ejecutar el procesador Python

Crear la configuración local a partir del ejemplo:

```powershell
Copy-Item config.example.json config.json
```

*(En Linux/macOS: `cp config.example.json config.json`.)*

`config.json` define:

| Campo | Descripción |
|---|---|
| `webhook_url` | URL de producción del Webhook (por defecto `http://127.0.0.1:5678/webhook/consultas`). |
| `inbox_dir` | Carpeta con las consultas `*.txt` (por defecto `inbox`). |
| `state_file` | Archivo JSON donde se persiste el estado (por defecto `data/state.json`). |

Ejecutar el procesador:

```powershell
python processor.py
```

Con una configuración alternativa (útil para probar sobre una copia aislada):

```powershell
python processor.py --config ruta/a/config.json
```

Ejemplo de salida:

```text
[resolved] consulta_001 (cursos)
[needs_review] consulta_012 (cursos)
[error] consulta_017: El Webhook devolvió HTTP 500
Resumen: 2 procesadas, 0 omitidas, 1 con error, 3 archivos.
```

### Re-ejecución e idempotencia

Volver a ejecutar `python processor.py` omite todas las consultas en estado final (`resolved` o `needs_review`) y reintenta únicamente las que estén en `error` (un intento por corrida).

### Consulta puntual con `ask.py`

Para probar el Webhook sin crear archivos ni alterar `data/state.json`:

```powershell
python ask.py "¿Programación Inicial es gratuito?"
```

Ver opciones y modo interactivo en [docs/uso_ask.md](docs/uso_ask.md).

### Códigos de salida de `processor.py`

| Código | Significado |
|---|---|
| `0` | Todo procesado sin errores. |
| `1` | Una o más consultas fallaron (quedan registradas como `error`). |
| `2` | Error de configuración (archivo ausente, JSON inválido o carpeta `inbox` inexistente). |
| `3` | Error de estado (archivo de estado corrupto o no persistible; no se sobrescribe). |
| `130` | Interrumpido por el usuario (`Ctrl+C`). |

## Cómo reproducir las pruebas

### Suite automatizada (29 pruebas unitarias)

Verifica contrato JSON, idempotencia, reintentos, estado corrupto, consulta vacía, fallo de conexión, configuración y protocolo de evaluación sin depender de n8n:

```powershell
python -m unittest discover -s tests -v
```

### Protocolo completo con n8n + Gemini en un comando

Con n8n activo y `workflow.json` publicado, `run_evaluation.py` ejecuta sobre una copia temporal aislada las 12 consultas públicas, la re-ejecución de idempotencia y la incorporación incremental de las 4 consultas propias, imprimiendo la tabla Markdown de resultados:

```powershell
python run_evaluation.py --output data/eval_despues.json
```

### Evidencias y pruebas funcionales

Todas las comprobaciones técnicas, los 12 casos públicos, los 4 casos propios (`consulta_013`–`consulta_016`) y la comparación de mejoras del workflow están documentados en [docs/pruebas.md](docs/pruebas.md).

## Decisiones, limitaciones y documentación

- **Diseño, workflow, prompt y decisiones:** [docs/diseno.md](docs/diseno.md)
- **Bitácora, aportes y uso de IA:** [docs/bitacora.md](docs/bitacora.md)
- **Pruebas y comparación antes/después:** [docs/pruebas.md](docs/pruebas.md)
- **Presentación y guion de demostración:** [presentacion/README.md](presentacion/README.md), [diapositivas](presentacion/Sistema Inteligente de Gestion de Consultas.pdf) y [pdf/defensa.pdf](pdf/defensa.pdf)
- **Especificación técnica y rúbrica de referencia:** [especificacion_tecnica.md](especificacion_tecnica.md) y [criterios_evaluacion.md](criterios_evaluacion.md)

### Limitaciones conocidas

- **Contrato vs. contenido:** Python garantiza el formato de la respuesta, pero no que el texto sea verdadero; el contenido se verificó a mano contra `knowledge_base.md`.
- **Variación del modelo:** aun con temperatura 0.1, una misma consulta puede variar. En una corrida `consulta_002` respondió «19:00 a 19:00» y al repetirla tres veces salió bien (ver [docs/pruebas.md](docs/pruebas.md), sección 4).
- **Redacción:** antes de la mejora del prompt el modelo podía contradecirse («Sí, es gratuito» ante «¿tiene costo?»).
- **Sin RAG:** enviar la documentación completa funciona para una base de 3 KB, pero no escalaría a documentos grandes.
- **Consultas finalizadas:** no se reprocesan; para cambiar una consulta hay que usar un identificador nuevo.
