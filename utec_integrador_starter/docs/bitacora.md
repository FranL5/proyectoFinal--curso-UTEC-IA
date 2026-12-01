# Bitácora del equipo

## Integrantes y acuerdos

| Integrante | Responsabilidad inicial | Revisa el trabajo de |
|---|---|---|
| Juliana | Entorno, workflow de n8n y prompt (tareas 1 y 3) | Integrante 2 (procesador Python) |
| (Integrante 2) | Procesador Python: lectura, validación, estado y errores (tarea 2) | Integrante 3 (pruebas) |
| (Integrante 3) | Integración y pruebas (tareas 4 y 5) | Juliana (workflow y prompt) |
| Las tres | Diseño, README, presentación y defensa (tareas 0 y 6) | Entre todas |

**Acuerdos del equipo**

- Nada se integra al repositorio sin que otra integrante lo pruebe y lo lea.
- El resultado esperado de cada prueba se escribe antes de ejecutarla.
- Las claves de Gemini no se guardan en código, configuración, capturas ni en esta bitácora. Cada integrante usa su propia clave.
- Cada sesión de trabajo deja una entrada en esta bitácora.
- Cuando se usa IA se registra para qué y cómo se verificó.
- Todas deben poder explicar las tres partes (Python, n8n y Gemini), no solo la propia.

## Registro de trabajo

### 2026-12-01 — Análisis y diseño (tarea 0)

- **Fecha y participantes:** 2026-12-01 — (completar)
- **Propósito de la sesión:** leer la documentación institucional y las 12 consultas, definir qué hace cada componente y cómo se aplica la política de estados.
- **Cambios realizados y evidencia asociada:** reparto de responsabilidades y acuerdos (esta bitácora); diseño en `docs/diseno.md`.
- **Decisiones y motivos:**
  - Python lee archivos, valida el JSON y guarda el estado; n8n lee la documentación y llama a Gemini; Gemini clasifica y responde o deriva.
  - Las consultas con varias preguntas se derivan completas si una parte no puede responderse (lo pide la especificación).
  - Se distingue negación explícita (permite responder) de ausencia de información (obliga a derivar).
- **Dificultades y cómo se investigaron:** (completar)
- **Uso de IA o ayuda externa y cómo se verificó:** se consultó a Claude para analizar las consultas y proponer el reparto; se contrastó con la especificación técnica y la documentación.
- **Material generado que se corrigió o descartó y motivo:** (completar)
- **Próximos pasos y responsables:** preparar el entorno en cada computadora — las tres.

### 2026-12-01 — Preparación del entorno (tarea 1)

- **Propósito de la sesión:** que cada integrante tenga n8n, la credencial de Gemini y la documentación funcionando en su computadora.

| Integrante | Fecha | Sistema | Python | n8n | knowledge_base.md montado | Credencial Gemini | Problemas y solución |
|---|---|---|---|---|---|---|---|
| Juliana | 2026-12-01 | Windows | 3.14.0 | 2.46.5 | Sí (3049 bytes) | Conecta OK | Ninguno |
| (Integrante 2) | | | | | | | |
| (Integrante 3) | | | | | | | |

- **Comandos de verificación:** `python --version`, `docker compose exec n8n n8n --version`, `docker compose exec n8n ls -l /files/knowledge/knowledge_base.md`.
- **Uso de IA o ayuda externa y cómo se verificó:** se consultó a Claude por los pasos para crear la credencial; se verificó con la prueba de conexión de n8n.
- **Próximos pasos y responsables:** construir el workflow de n8n (tarea 3) — Juliana.