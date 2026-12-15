# Presentación y demostración — Centro Horizonte

**Equipo The Dreamers of the Horizon:** Juliana Méndez, Luis Noya y Francisco Lema.

- **Presentación (diapositivas):** [Sistema Inteligente de Gestion de Consultas.pdf](Sistema Inteligente de Gestion de Consultas.pdf)
- **Documento de apoyo para preguntas:** [pdf/defensa.pdf](../pdf/defensa.pdf)
- **Documentos de respaldo:** [Diseño](../docs/diseno.md) · [Bitácora](../docs/bitacora.md) · [Pruebas](../docs/pruebas.md) · [README](../README.md)

---

## 1. Distribución (10 minutos en total)

> Todos los integrantes deben poder responder preguntas sobre Python, n8n, Gemini y las decisiones del equipo, más allá de quién presente cada bloque.

| Tiempo | Presenta | Diapositivas | Contenido |
|---|---|---|---|
| 0:00–2:30 | Juliana | 1 a 4 | Problema, arquitectura y recorrido de una consulta |
| 2:30–4:30 | Luis | 6 y 7 | Política de estados y resultados (16/16, 12 omitidas, 29 pruebas) |
| 4:30–7:00 | Francisco | Cómo trabajamos · Problemas · Mejora evaluada | Proceso del equipo, problemas resueltos y mejora con evidencia |
| 7:00–9:00 | Todo el equipo | — | Video de la demostración |
| 9:00–10:00 | Luis | Uso de IA · Decisiones · Cierre | Aprendizajes y límites |

La diapositiva 5 (Validaciones del contrato) queda de respaldo para preguntas.

---

## 2. Demostración (video de 2 minutos)

La demostración se presenta como un video grabado previamente, para no depender de la red ni de la cuota de Gemini durante la defensa. Durante la grabación se recortan las esperas (respuesta de Gemini y arranque de n8n).

### Preparación antes de grabar

1. Levantar n8n: `docker compose up -d --wait`.
2. Verificar que `workflow.json` esté importado, con la credencial de Gemini y el workflow **publicado**.
3. Tener `config.json` creado a partir de `config.example.json`.
4. Correr `python processor.py` para que `data/state.json` ya tenga las 16 consultas procesadas.

### Secuencia del video

| Tiempo | Qué se muestra | Qué se demuestra |
|---|---|---|
| 0:00–0:25 | `data/state.json` → `consulta_006`, junto a la frase de `knowledge/knowledge_base.md` que la respalda | Consulta **resuelta** con información respaldada (`resolved`, fuente `institucion`) |
| 0:25–0:45 | `consulta_012` en `data/state.json` | Consulta **derivada** a revisión humana (`needs_review`, `answer: null`, ambigua porque hay tres cursos) |
| 0:45–1:05 | `docker compose stop` y creación de `inbox/consulta_017.txt` con «¿Cuándo empieza Seguridad Digital Cotidiana?» | Simulación de **fallo técnico**: n8n no disponible |
| 1:05–1:25 | `python processor.py` → `consulta_017` en `[error]` y las 16 anteriores `[omitida]` | El fallo queda registrado sin perder resultados previos |
| 1:25–1:35 | `docker compose up -d --wait` | Se restablece el servicio |
| 1:35–2:00 | `python processor.py` → solo se reintenta `consulta_017`, que pasa a `resolved` | **Recuperación** tras el fallo |

### Después de grabar

Borrar `inbox/consulta_017.txt` para no dejarla en el repositorio sin documentar.

### Reproducir la demostración en vivo

Si se pide repetirla en vivo, se siguen los mismos pasos de la tabla anterior.

---

## 3. Preguntas probables

- **¿Por qué no usaron RAG?** `knowledge_base.md` mide 3 KB; inyectarla completa evita perder contexto y mantiene el sistema simple. No escalaría a documentos grandes.
- **¿Por qué `horarios` existe como categoría pero no como fuente?** La categoría es el tema principal; los horarios figuran en la sección `calendario`.
- **¿Qué garantiza que Gemini no rompa el sistema?** Dos capas: el nodo Code de n8n fuerza el `id` y extrae el JSON, y `processor.py` valida estrictamente los 6 campos; cualquier desvío queda como `error` recuperable.
- **¿Cómo distinguen contrato válido de calidad de respuesta?** Python valida el contrato automáticamente; el contenido se revisó a mano contra la documentación. Así encontramos el «Sí, es gratuito» y el «19:00 a 19:00» (ver `docs/pruebas.md`).
- **¿Por qué `error` no lo devuelve Gemini?** Porque representa un fallo técnico (red, HTTP, JSON inválido, consulta vacía), responsabilidad de Python, no una decisión del modelo.
- **¿Negación explícita o ausencia de información?** Una negación explícita permite responder (`consulta_015`: no se ofrece certificación internacional); «no hay información publicada» obliga a derivar (`consulta_010`, `consulta_011`).
- **¿Qué modificación hicieron y cómo saben que funcionó?** Dos reglas en el prompt, motivadas por problemas observados; se compararon las 16 consultas antes y después, y se repitió tres veces la consulta que falló para descartar que la causara el cambio.
