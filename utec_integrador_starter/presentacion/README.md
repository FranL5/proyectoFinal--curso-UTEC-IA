# Presentación y demostración — Centro Horizonte

Material de coordinación para la presentación oral y defensa del proyecto integrador **Sistema Inteligente de Gestión de Consultas**.

- **Equipo:** Juliana Méndez, Luis Noya y Francisco Lema.
- **Documento de apoyo visual (6 páginas):** [pdf/defensa.pdf](../pdf/defensa.pdf) *(completar nombres en la portada antes de proyectar/entregar)*.
- **Documentos de respaldo:** [Diseño](../docs/diseno.md) · [Bitácora](../docs/bitacora.md) · [Pruebas](../docs/pruebas.md) · [README](../README.md).

---

## 1. Resumen de la solución (1 minuto)

Separamos el sistema en dos capas claras para combinar flexibilidad de lenguaje con robustez de ingeniería:

- **Orquestación, validación y estado (`processor.py`):** lee `inbox/*.txt`, evita reprocesar consultas finalizadas (`resolved`/`needs_review`), valida estrictamente el contrato JSON de 6 campos, persiste de forma atómica en `data/state.json` y registra fallos técnicos como `error` sin corromper resultados previos.
- **Inteligencia y contexto (`workflow.json` en n8n + Gemini `gemini-3.5-flash-lite`):** lee `knowledge/knowledge_base.md` desde disco en modo solo lectura, inyecta el documento completo (3 KB, sin RAG) con la política de estados y devuelve la clasificación, respuesta o motivo de derivación y fuentes citadas.

---

## 2. Distribución sugerida para la defensa

> Acuerdo del equipo: **todos los integrantes deben poder responder preguntas sobre Python, n8n y Gemini**, más allá de quién conduzca cada bloque.

1. **Problema, arquitectura y diseño (Juliana):** límites del sistema, separación de responsabilidades, workflow en n8n y decisiones del prompt.
2. **Procesador Python, contrato y persistencia (Luis):** validación estricta en `validate_response`, idempotencia, escritura atómica, códigos de salida y suite de 29 pruebas unitarias.
3. **Integración, pruebas y mejora evaluada (Francisco):** recorrido completo de las 12 consultas públicas + 4 casos propios, pruebas técnicas, unificación/mejora del workflow y conclusiones.

---

## 3. Guion de demostración en vivo (5–7 minutos)

### Preparación previa

- Iniciar Docker Desktop y levantar n8n: `docker compose up -d --wait`.
- Verificar que `workflow.json` esté importado, con la credencial de Gemini conectada y el switch **Active/Published** encendido.
- Tener `config.json` apuntando a `http://127.0.0.1:5678/webhook/consultas` y una copia limpia de `data/state.json` para la demo.

### Secuencia en vivo

1. **Entorno y workflow activo:** ejecutar `docker compose ps` y mostrar el workflow abierto y activo en `http://localhost:5678`, señalando los nodos (Webhook → Validar solicitud → Leer base → Extraer texto → Gemini → Validar y normalizar → Respond to Webhook).
2. **Caso `resolved` (consulta puntual):**
   ```powershell
   python ask.py "¿Programación Inicial es gratuito?"
   ```
   Mostrar `status: resolved`, `answer` sustentada y `sources: ["cursos"]`.
3. **Procesamiento del lote completo (incluye `resolved` y `needs_review`):**
   ```powershell
   python processor.py
   ```
   Mostrar en consola y en `data/state.json` un caso `resolved` (ej. `consulta_002`, destacando categoría `horarios` con fuente `calendario`), un caso `needs_review` multi-parte (`consulta_009` o `consulta_010`), un caso de gestión humana (`consulta_013`) y un caso fuera de alcance (`consulta_014`, `sources: []`).
4. **Idempotencia (no reprocesamiento):** volver a ejecutar `python processor.py` y mostrar que todas las consultas finalizadas figuran como `[omitida]` sin generar nuevas ejecuciones en n8n.
5. **Fallo técnico y recuperación:**
   - Detener n8n (`docker compose stop`), agregar una consulta nueva (o usar una copia de configuración con un archivo nuevo) y correr `python processor.py` → mostrar `[error]` registrado en `state.json`, código de salida `1` y preservación de las consultas previas.
   - Volver a iniciar n8n (`docker compose up -d --wait`) y re-ejecutar `python processor.py` → mostrar que solo se reintenta la consulta en `error` y pasa a estado final.
6. **Pruebas automatizadas:**
   ```powershell
   python -m unittest discover -s tests -v
   ```
   Mostrar las 29 pruebas en verde cubriendo contrato, estado corrupto (código `3` sin sobrescribir), consulta vacía, fallo de conexión y protocolo de evaluación.

---

## 4. Puntos clave para preguntas del tribunal

- **¿Por qué no usaron RAG?** `knowledge_base.md` mide 3 KB; inyectarla completa evita pérdida de contexto por chunking y mantiene el sistema simple y reproducible.
- **¿Por qué `horarios` existe como categoría pero no como fuente?** La especificación distingue tema principal (`category`) de sección documental (`sources`); los horarios figuran dentro de la sección `calendario`.
- **¿Qué garantiza que Gemini no rompa el sistema?** Dos capas: el nodo Code de n8n fuerza el `id` del request y extrae el JSON; luego `processor.py` valida estrictamente los 6 campos y convierte cualquier desvío en `error` técnico recuperable.
- **¿Cómo distinguen contrato válido de calidad de respuesta?** `processor.py` verifica el contrato automáticamente; la veracidad y pertinencia de fuentes/derivaciones se verifica mediante revisión humana documentada en [docs/pruebas.md](../docs/pruebas.md).
- **¿Por qué `error` no lo devuelve Gemini?** Porque `error` representa un fallo técnico (red, HTTP, JSON inválido, archivo vacío) responsabilidad exclusiva de Python, nunca una decisión funcional del modelo.
- **¿Cómo tratan una negación explícita frente a la ausencia de información?** Una negación explícita dentro del alcance institucional permite responder `resolved` (ejemplo claro: `consulta_015`, *"no se ofrece certificación internacional"* en `certificaciones`), mientras que *"no hay información publicada"* (ej. cuotas o cursos presenciales en enero de 2027) obliga a derivar con `needs_review`.
