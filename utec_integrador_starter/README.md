# Sistema inteligente de gestión de consultas — starter

Este paquete prepara el entorno de trabajo del Centro Horizonte, una institución ficticia. El equipo construirá el procesador Python y el workflow de n8n que utiliza Gemini para responder consultas con evidencia o derivarlas a revisión humana.

## Por dónde empezar

1. Consulten la consigna oficial y las tareas del proyecto en la plataforma.
2. Consulten los [criterios de evaluación](criterios_evaluacion.md).
3. Comiencen con las tareas de la plataforma y registren las decisiones del equipo. En «Preparar y verificar el entorno», sigan la [guía de inicio](guia_de_inicio.md).
4. Durante el diseño, la implementación y las pruebas, consulten la [especificación técnica](especificacion_tecnica.md).

La plataforma presenta el proyecto y sus tareas. La especificación define el intercambio de datos y los estados; la guía explica cómo preparar y comprobar las herramientas. Este README se actualizará para explicar cómo funciona y cómo se reproduce la solución del equipo.

## Qué incluye el paquete

| Archivo o carpeta | Función |
|---|---|
| `compose.yaml` | Instancia local de n8n con versión fijada y volumen persistente |
| `knowledge/knowledge_base.md` | Documentación sintética del Centro Horizonte |
| `inbox/consulta_*.txt` | Doce consultas públicas de entrada |
| `http_client.py` | Función `call_n8n` para el transporte HTTP |
| `config.example.json` | Configuración local de ejemplo, sin claves |
| `data/.gitkeep` | Carpeta para los archivos de ejecución locales |
| `plantillas/` | Modelos vacíos de diseño, bitácora y pruebas |
| `guia_de_inicio.md` | Preparación, verificaciones del entorno y diagnóstico |
| `especificacion_tecnica.md` | Contrato JSON y política de estados requeridos para implementar y probar |
| `criterios_evaluacion.md` | Rúbrica pública y evidencias evaluadas |

El equipo desarrollará `processor.py` y `workflow.json` siguiendo la consigna de la plataforma y la especificación técnica.

Pueden usar las plantillas de `plantillas/` para crear los documentos de `docs/` al comenzar el primer hito. Si ya escribieron sus documentos, conserven ese trabajo. Las plantillas no son evidencias de trabajo hasta que el equipo las complete.

## Ejecutar el procesador de consultas

`processor.py` recorre la carpeta `inbox/`, envía cada consulta al Webhook de n8n,
valida la respuesta contra el contrato y persiste el resultado en el archivo de estado.

### Requisitos previos

- Python 3.11 o posterior.
- n8n iniciado y el workflow activo (ver «Iniciar n8n»).
- Configuración local: copiar `config.example.json` a `config.json` y ajustar los valores.

```bash
cp config.example.json config.json
```

`config.json` define:

| Campo | Descripción |
|---|---|
| `webhook_url` | URL del Webhook de n8n (por defecto `http://127.0.0.1:5678/webhook/consultas`). |
| `inbox_dir` | Carpeta con las consultas `*.txt` (por defecto `inbox`). |
| `state_file` | Archivo JSON donde se persiste el estado (por defecto `data/state.json`). |

Las rutas relativas se resuelven contra la carpeta del archivo de configuración.

### Ejecución

Desde la carpeta del starter:

```bash
python processor.py
```

Con una configuración alternativa:

```bash
python processor.py --config ruta/a/config.json
```

El procesador:

1. Lee todas las consultas `inbox/*.txt` ordenadas por nombre.
2. Omite las que ya tienen estado final (`resolved` o `needs_review`).
3. Envía cada consulta al Webhook como `{"id": <nombre_archivo>, "question": <contenido>}`.
4. Valida `id`, `category`, `status`, `answer`, `reason` y `sources`.
5. Guarda el estado de forma atómica en `state_file`.

Cada archivo se reporta con una línea de resultado:

```text
[resolved] consulta_001 (horarios)
[needs_review] consulta_002 (inscripciones)
[error] consulta_003: El Webhook devolvió HTTP 500
Resumen: 2 procesadas, 0 omitidas, 1 con error, 12 archivos.
```

### Re-ejecución

Es seguro volver a ejecutarlo: las consultas con estado final se omiten y los
registros con estado `error` se reintentan en la siguiente ejecución.

### Códigos de salida

| Código | Significado |
|---|---|
| `0` | Todo procesado sin errores. |
| `1` | Una o más consultas fallaron (quedan registradas como `error`). |
| `2` | Error de configuración (archivo ausente, JSON inválido o carpeta `inbox` inexistente). |
| `3` | Error de estado (archivo de estado ilegible o no persistible). |
| `130` | Interrumpido por el usuario (Ctrl+C). |

### Solución de problemas

- **`Error de configuración`**: verificá que `config.json` exista y tenga `webhook_url`,
  `inbox_dir` y `state_file` como cadenas no vacías.
- **`Error de estado`**: el archivo de estado contiene JSON inválido; corregilo o eliminalo
  manualmente (no se sobrescribe solo).
- **Errores de Webhook**: confirmá que n8n esté activo y el workflow publicado. Podés
  probar la conexión con `python ask.py "consulta de prueba"`.

## Documentación de la solución del equipo

Durante el proyecto, reemplacen esta sección con información concreta:

- Nombre del equipo e integrantes.
- Qué construyeron y cómo recorre el sistema una consulta.
- Cómo configurar e importar el workflow, seleccionar la credencial y ejecutar el procesador desde una copia limpia. Pueden enlazar la guía común para la instalación.
- Cómo reproducir las pruebas y dónde consultar sus evidencias.
- Decisiones, resultados y limitaciones, con enlaces a `docs/diseno.md`, `docs/bitacora.md` y `docs/pruebas.md`.
- Presentación y demostración en `presentacion/README.md`.

Antes de entregar, el README debe describir su solución y contener comandos que hayan comprobado.
