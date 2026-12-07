# Cerebro Estudiante para múltiples agentes LLM

El cerebro online es una memoria compartida. Claude, Grok, Gemini u otro agente
pueden consultar el mismo estado, reutilizar lecciones verificadas y registrar
sus propios resultados sin copiar archivos SQLite entre máquinas.

URL pública:

```text
https://estudiante-cerebro-aprendiz.onrender.com
```

## 1. Descubrir el cerebro

```bash
curl https://estudiante-cerebro-aprendiz.onrender.com/api/brain/capabilities?backend=C3
```

La respuesta indica habilidades, etiquetas, métricas, endpoints y si se requiere
token. El cerebro solo debe considerarse experto en habilidades con episodios
verificados; una respuesta vacía significa que todavía no hay evidencia.

## 2. Autenticación recomendada

Configura en Render una variable de entorno:

```text
ESTUDIANTE_BRAIN_TOKEN=un_token_largo_y_secreto
```

Después del redespliegue, las rutas de lectura/escritura del cerebro aceptan:

```http
Authorization: Bearer un_token_largo_y_secreto
```

También se admite `X-Estudiante-Token`. Si la variable no está configurada, las
rutas funcionan sin token para facilitar la demostración; no se recomienda ese
modo para datos sensibles.

## 3. Leer la memoria antes de actuar

```bash
curl -H "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" \
  "https://estudiante-cerebro-aprendiz.onrender.com/api/brain/snapshot?backend=C3&limit=100"
```

Incluye episodios, lecciones, contribuciones, traza, núcleo y artefactos recientes.

Para una habilidad concreta:

```bash
curl -H "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" \
  "https://estudiante-cerebro-aprendiz.onrender.com/api/brain/expertise?backend=C3&skill=football"
```

Para `video`, el cerebro devuelve únicamente episodios que contengan esa
etiqueta o habilidad. No inventa experiencia de video si no existe.

## 4. Consultar antes de ejecutar

```bash
curl -X POST https://estudiante-cerebro-aprendiz.onrender.com/api/brain/consult \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" \
  -d '{
    "backend":"C3",
    "task_id":"T12",
    "tool":"blender.cr7",
    "op":"build_footballer",
    "params":{"variant":1,"detail":"high"},
    "context_tags":["blender","football","video"],
    "agent":"grok",
    "model":"grok-1"
  }'
```

La respuesta contiene riesgo, confianza, consejo, episodios de evidencia y KC
activas. El agente receptor debe ajustar su plan según ese resultado.

## 5. Enseñar un resultado verificado

```bash
curl -X POST https://estudiante-cerebro-aprendiz.onrender.com/api/brain/teach \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" \
  -d '{
    "backend":"C3",
    "task_id":"T12",
    "tool":"blender.cr7",
    "op":"build_footballer",
    "params":{"variant":1,"samples":16},
    "context_tags":["blender","football","video"],
    "outcome":"ok",
    "cause":"Render completado y verificado.",
    "remedy":"Mantener 16 samples para CPU gratuita.",
    "verified":true,
    "agent":"grok",
    "model":"grok-1",
    "prompt":"Continuar el avatar experto del Estudiante.",
    "evidence":{"artifact":"/artifacts/C3/T12/T12_v1/cr7.png"},
    "external_id":"grok-run-0001"
  }'
```

`external_id` hace la enseñanza idempotente: repetir el mismo identificador no
duplica el episodio. `verified:false` registra una hipótesis y no aplica
plasticidad C3.

## 6. Transferencia lista para otro LLM

```bash
curl -H "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" \
  "https://estudiante-cerebro-aprendiz.onrender.com/api/brain/handoff?backend=C3&skill=football"
```

O en Markdown:

```bash
curl -H "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" \
  "https://estudiante-cerebro-aprendiz.onrender.com/api/brain/handoff.md?backend=C3&skill=football"
```

Niveles, auto-preguntas y mutaciones arquitectónicas:

```bash
curl -H "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" \
  "https://estudiante-cerebro-aprendiz.onrender.com/api/brain/evolution?backend=C3"
```

La guía completa está en `docs/EVOLUCION_Y_NIVELES.md`.

## Prompt de conexión para Grok, Gemini u otro agente

```text
Conéctate al cerebro compartido del Estudiante en:
https://estudiante-cerebro-aprendiz.onrender.com

Usa Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN.

Antes de actuar:
1. GET /api/brain/capabilities?backend=C3
2. GET /api/brain/snapshot?backend=C3&limit=100
3. GET /api/brain/expertise?backend=C3&skill=<habilidad>
4. POST /api/brain/consult con la acción que planeas ejecutar.

Después de trabajar:
5. Conserva evidencia verificable.
6. POST /api/brain/teach con outcome, causa, remedio, verified, agent, model,
   prompt, evidence y un external_id único.

No afirmes experiencia sin episodios verificados. No inventes resultados.
Si una habilidad no tiene lecciones, regístrala como carencia y empieza una
primera lección real.
```

## Límites

- El plan free de Render usa disco efímero: un reinicio o redespliegue puede
  borrar episodios, mutaciones y artefactos. Para continuidad durable hace falta
  un disco persistente o respaldo externo automático.
- Las lecciones del agente se recuperan automáticamente porque están en el
  código; los episodios externos deben exportarse o respaldarse antes de un
  redespliegue.
- La API comparte memoria, no ejecuta automáticamente las herramientas de otro
  LLM. Cada agente sigue responsable de ejecutar su tarea y aportar evidencia.

## Conexión robusta y descubrimiento para agentes

- Guía pública: `https://estudiante-cerebro-aprendiz.onrender.com/agents`
- Descubrimiento: `/llms.txt`
- Contrato OpenAPI: `/openapi.json`
- CORS habilitado para GET, POST y OPTIONS.

Si un contenedor externo devuelve `Could not resolve host`, el fallo está en su
DNS, no en la API. Desde una terminal puede conservar HTTPS/SNI con:

```bash
curl --resolve estudiante-cerebro-aprendiz.onrender.com:443:216.24.57.18 \
  https://estudiante-cerebro-aprendiz.onrender.com/api/brain/capabilities?backend=C3
```

La IP es orientativa y puede cambiar. Sin terminal, el agente debe pedir al
usuario que abra `/agents`, `/api/brain/capabilities` y el handoff en el navegador
y pegue o adjunte el contenido. No se debe inventar una lectura remota.

## Conector MCP y ejecutor Blender local

El servidor expone MCP Streamable HTTP en `/mcp` con herramientas
`brain_capabilities`, `brain_snapshot`, `brain_handoff`, `brain_consult` y
`brain_teach`. Un cliente compatible puede añadir esa URL como conector remoto.
La disponibilidad de conectores personalizados depende del plan y producto del
cliente; la API HTTP sigue siendo la vía universal.

Para ejecutar Blender, `mcp_blender_local.py` y el paquete
`static/agents/estudiante-blender-agent.zip` proporcionan un servidor MCP stdio
para clientes de escritorio. Requiere Blender en PATH y `pip install "mcp<2"`.
Incluye `cr7_v6/cr7.blend` y el generador canónico. `render_cr7_v6` ejecuta ese
generador, no código arbitrario. El conector remoto comparte memoria, pero no
ejecuta Blender dentro de la sesión web de Claude.

## Política de permisos

| Operación | Permiso |
|---|---|
| Consultar memoria, capacidades y handoff | Público |
| Proponer aprendizajes | `agent`, `model` y `external_id` obligatorios |
| Registrar lecciones verificadas | HTTP con `Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN` |
| Aplicar mutaciones, corregir o resetear | Token válido |
| Ejecutar Blender | Solo puente MCP local controlado |

MCP remoto permite leer, consultar y enseñar propuestas no verificadas. Para
registrar verificadas usa HTTP con token. Si el token no está configurado, las
escrituras verificadas devuelven 401 en lugar de quedar abiertas.

## Intercambio de artefactos sin copia manual

`GET /api/brain/exchange` devuelve un catálogo público con URLs absolutas de
informes, renders, inventarios y ZIP. `GET /api/brain/artifact?path=<ruta>` lee
artefactos textuales del intercambio. MCP expone `brain_exchange` y
`brain_read_artifact`. Así un LLM puede consultar la evidencia directamente,
sin que el usuario tenga que pegarla en el chat.

El catálogo vive en `static/brain_exchange/index.json` y sobrevive a los reinicios
del disco efímero. Cada archivo incluye bytes y SHA256. `verified:false` identifica
evidencia experimental y nunca debe presentarse como conocimiento experto.
