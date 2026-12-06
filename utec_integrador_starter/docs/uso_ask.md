# Uso rápido de `ask.py`

Hace una consulta suelta al Webhook y muestra la respuesta. No crea archivos de entrada y no modifica `data/state.json`.

## Requisitos

- n8n activo y el workflow publicado.
- `config.json` (si no existe, usa `config.example.json`).

## Modo interactivo

```text
cd utec_integrador_starter
python ask.py
```

Escribí una pregunta y Enter. Para terminar: `salir`.

## Una sola consulta

```text
python ask.py "¿Programación Inicial es gratuito?"
```

## Opciones

```text
python ask.py --config otra-config.json "¿Cuánto dura el curso?"
```

## Salida

- `resolved`: muestra la respuesta.
- `needs_review`: muestra el motivo de la derivación.
- Siempre muestra categoría, fuentes y el `id` automático (`ask_fecha_hora`).

## Problemas comunes

- `HTTP 404`: el workflow no está publicado/activo.
- `HTTP 500`: revisar la credencial de Gemini y la pestaña **Executions**.
- Error de configuración: copiar `config.example.json` a `config.json`.
