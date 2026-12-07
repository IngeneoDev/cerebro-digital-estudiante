# Estudiante v0

Repositorio de construcción y evaluación del Estudiante v0 descrito en el documento
“Proyecto Estudiante: cerebro aprendiz con núcleo de conectoma” (v0.1, 2026-12-06).

## Conectar agentes externos

Claude, ChatGPT, Gemini u otro agente: https://estudiante-cerebro-aprendiz.onrender.com/agents

## Estado

- Fase actual: **F7 completada; decisión: gana C3 (núcleo bio lite)**.
- Solo CPU. No se instalan CUDA ni pesos de LLM.
- Las métricas se generan con scripts reproducibles en `bench/` y se guardan en `results/`.

## Uso

```bash
make install
make check
make bench
make f1
make f2
make f3
make f5
make bench
make web
```

`make env` regenera únicamente el benchmark de entorno. `make bench` ejecuta la
comparación C0–C4 con tres semillas y genera `results/f6_*.csv`,
`results/f6_decision.json` y `results/f6_summary.png`.

`make check` ejecuta los tests de entorno y del extractor FlyWire, incluido un
smoke test de Brian2 con codegen C++ y una comprobación de Blender en modo sin
interfaz. `make f1` reproduce el ejemplo de activación de Shiu sobre el
subcircuito inducido de dos saltos alrededor de las 21 neuronas azucareras y MN9.
El modelo completo no se materializa por memoria; el alcance reducido y las
métricas quedan declarados en `results/f1_shiu_*.csv`. `make f2` mide castigo,
recuperación y no contaminación del núcleo lite, y genera `results/f2_lite.png`.
`make f3` construye el subcircuito FlyWire, elige empíricamente el compartimento
DAN y verifica el núcleo spiking; genera `results/f3_spiking.png`.

La API común está en `estudiante.api.Estudiante`: `consult`, `record`, `ask` y
`correct`. El backend se elige con `C0`–`C4`; C1/C2 son las líneas base, C3 el
núcleo lite y C4 el spiking. La memoria SQLite no admite cuerpos de correo.

`make f5` ejecuta T01–T10 con tres variantes y guarda `results/runs.json`,
`results/runs.csv` y `results/benchmark.sqlite`. Gmail es simulado; Blender corre
headless con Cycles CPU sin denoise. Las muestras humanas de T01–T03 siguen
pendientes y están marcadas explícitamente.

El informe final está en [`REPORT.md`](REPORT.md): C3 reduce los errores
repetidos 88,9 % en v2 y 96,0 % en v3 frente a C2; C4 no es evaluable por fallo
de calibración en una de las tres semillas.

## Consola web

`make web` abre una consola docente en `http://0.0.0.0:8000`. Permite pedir
tareas T01–T10, elegir variante y plan, ejecutar el verificador real, inyectar
errores docentes simulados, corregir causas y observar episodios, lecciones,
neuromoduladores y métricas. C3 es el backend por defecto; C0–C2 se pueden
elegir para comparar. La memoria SQLite se guarda en `data/web/` y C3 reconstruye
su plasticidad desde los episodios verificados al reiniciar.

La consola no conecta un LLM ni servicios externos. El parser de tareas es por
palabras clave y los errores simulados quedan marcados explícitamente.

El botón **Hacer tarea Estudiante** lanza un trabajo en segundo plano. El panel
**Sincronización en vivo** muestra y persiste cada paso: prompt, diagnóstico de
Python/Blender/Playwright/Chromium, validación de URL, consulta al cerebro,
comandos, verificación, episodio, castigo o refuerzo y entregable. Los fallos
reales se clasifican (`playwright_not_installed`, `chromium_not_installed`,
`command_not_found`, `command_timeout`, etc.) y se enseñan a C3; un segundo
intento con el mismo entorno consulta esa memoria. Todas las tareas dejan un
archivo descargable, incluido un resumen sin cuerpos de correo para T01.

La sincronización automática enseña además tres incidentes reales del agente en
Render —extracción de Blender sin `xz-utils`, paquetes nativos incorrectos en
Debian 13 y timeout de T12 con 48 samples— junto con sus correcciones
verificadas. Es idempotente y también se puede ejecutar con **Sincronizar
lecciones reales del agente**.

La ruta `/brain3d` muestra una representación 3D macroscópica e interactiva del
cerebro funcional: PN, KC, MBON, DAN y anillos de memoria. Se puede girar,
acercar, pausar y enseñar fallos o refuerzos en vivo. La animación es una
visualización didáctica del estado real de C3, no un atlas anatómico completo.

## Cerebro compartido para múltiples LLMs

Claude, Grok, Gemini u otro agente puede conectarse al mismo cerebro online y
continuar el trabajo sin copiar SQLite. La API permite descubrir capacidades,
leer snapshots, consultar riesgo, filtrar experiencia por habilidad, enseñar
resultados verificados y generar una transferencia Markdown. Cada contribución
guarda agente, modelo, prompt, evidencia y un `external_id` idempotente.

La guía completa, ejemplos `curl` y un prompt listo para otro LLM están en
[`docs/API_CEREBRO_MULTI_LLM.md`](docs/API_CEREBRO_MULTI_LLM.md). La variable
`ESTUDIANTE_BRAIN_TOKEN` protege las rutas con `Authorization: Bearer` cuando
está configurada en Render.

## Estructura

```text
src/estudiante/   librería
envs/             entornos Gmail, Blender, filesystem y Python
tasks/            tareas T01–T13
bench/            benchmarks reproducibles
tests/            tests
results/          CSV y gráficos generados
docs/BITACORA.md  bitácora por fase
data/             datos FlyWire/Shiu (no versionados)
```

## Seguridad

Las credenciales van en `.env`, que está ignorado por Git. El Estudiante no guarda
cuerpos de correos ni entrena pesos con salidas de proveedores LLM.

## Thor 3D y córtex digital hipotético

T11 enseña al Estudiante a construir un **Thor nórdico estilizado original** en
Blender headless. La ruta `/cortex3d` muestra el avatar generado y seis regiones
de un córtex digital que crece con lecciones verificadas. Desde esa vista se
puede enseñar T11, inyectar un fallo docente y corregirlo con un plan seguro.
El crecimiento es una regla computacional transparente: no es tejido biológico,
no afirma homología anatómica mosca→córtex humano y no está biológicamente
validado. El alcance, las fuentes y los límites están en
[`docs/CORTEX_T11.md`](docs/CORTEX_T11.md).

### Clase de Thor en vivo

`/thor` muestra el PNG verificado junto a una clase guiada de seis pasos. El
docente presenta el objetivo, consulta una variante nueva, inyecta un fallo
didáctico, corrige la causa y ejecuta el plan seguro. Al final compara el riesgo
actual con un núcleo virgen, muestra las KC activas, las sinapsis KC→MBON
modificadas y el crecimiento cortical. `/api/preview` permite consultar sin
escribir; `/api/thor-evidence` expone esa evidencia desde el estado real de C3.
La consola principal también muestra una miniatura de Thor y acceso directo.

## CR7, foto de referencia y switch Maestro/Estudiante

T12 construye un avatar futbolístico 3D estilizado inspirado en CR7. La variante
de retrato ajusta la pose a brazos cruzados y la vestimenta a camiseta roja,
detalles verdes y pantalón verde. La foto de referencia de Getty Images se
muestra junto al render; la similitud métrica es solo de paleta HSV y **no**
verifica identidad facial. No es un escaneo biométrico ni una reconstrucción
fotogramétrica.

La consola principal tiene un campo **Prompt** y un switch:

- **OFF · Estudiante:** ejecuta la tarea directamente con Blender.
- **ON · Maestro LLM:** envía el prompt y la foto de referencia a OpenAI,
  Anthropic o Gemini, ejecuta el script Blender devuelto y guarda su resultado.

El usuario configura proveedor, modelo y API key en la sección **Configurar
cerebro maestro**. La clave se guarda en `data/web/config/master.json`, con
permisos restringidos, y nunca se devuelve por la API.

### Foto original, Maestro y Estudiante

La comparativa muestra tres paneles: **foto original de referencia**, **edición
Blender del agente maestro** y **resultado del Estudiante**. La foto no se
presenta como render ni como modelo 3D. El Maestro se ejecuta de forma
independiente en `workspaces/MASTER/T12/T12_v1/`; el Estudiante escribe en
`workspaces/C3/T12/T12_v1/`. Ambos entregan PNG, JSON y `.blend` descargables.

Mientras no haya API, el switch ON ejecuta `/api/master/agent`, que usa la
edición mantenida por el agente maestro en Blender headless. No se simula una
respuesta LLM ni se retoca la fotografía original.

La comparativa muestra ambos resultados con botones **Like/Dislike** independientes.
El Estudiante permanece oculto hasta pulsar **Hacer tarea Estudiante** o **Mostrar
aprendizaje Estudiante**. Una ejecución del Maestro calificada con Like se guarda
como fuente de enseñanza; su script se copia al workspace del Estudiante y su ID
se incorpora a la firma del episodio. Un Dislike la excluye como fuente.

El Estudiante sigue siendo un modelo procedural propio: aprender de un maestro
significa usar su ejecución aprobada como referencia y registro, no copiar sus
pesos ni afirmar que comprende como un humano. Las ejecuciones y calificaciones
se guardan en SQLite para inspección y reproducción.

### Calidad del retrato y aprendizaje verificable

La variante 1 de T12 no acepta un render solo porque contenga los objetos
obligatorios. El verificador exige además:

- similitud de paleta HSV con la foto **≥ 0,72**;
- cobertura roja de la camiseta **≥ 8 %**;
- cobertura verde **≥ 3 %**.

La edición anterior cubría 2,4 % de rojo y 2,1 % de verde, con paleta 0,70. El
Estudiante registró ese resultado como **fallo real** (episodio #22). Tras
corregir encuadre, colores, cabeza adulta, brazos cruzados y detalles, la nueva
edición obtuvo paleta **0,8503**, rojo **13,17 %** y verde **9,45 %** (episodio
#23). El núcleo C3 aplica castigo ante el fallo verificado y refuerzo positivo
ante el éxito verificado; después de la corrección el riesgo de la firma bajó a
**0,379**. La comparación visual está en `results/cr7_foto_antes_despues.png`.

## T13 · Investigación web real del Estudiante

La tarea **T13** enseña al mismo cerebro digital del Estudiante a investigar con
**Playwright + Chromium headless**. No utiliza al Maestro ni una API LLM.

1. Selecciona **T13 · Investigar en la web**.
2. Escribe el prompt y añade una URL HTTP/S por línea.
3. La variante v1 abre una fuente, v2 hasta dos y v3 hasta tres.
4. Pulsa **Hacer tarea Estudiante**.

El navegador abre las páginas, extrae título, texto, encabezados y enlaces, y
guarda una captura por fuente. `research.json` contiene URL solicitada/final,
código HTTP, tiempo, número de caracteres y hashes SHA256 del texto, HTML y
captura. El verificador recomprime los hashes y valida las imágenes.

La consola muestra la captura, extractos relevantes, enlaces y descarga de
evidencia. La selección de extractos es determinista por coincidencia de
términos: **no es una síntesis de LLM** y no garantiza la veracidad de la fuente.
El episodio se registra en la memoria SQLite, consulta el núcleo C3 y aparece en
la línea temporal y el córtex. Las lecciones de fallo deprimen KC→MBON y los
éxitos verificados aplican un refuerzo positivo menor; ambos se reproducen al
reiniciar el servicio.

### Seguridad y límites

- Solo HTTP/S; se rechazan credenciales en la URL y direcciones privadas,
  loopback, link-local o multicast. Las redirecciones y subrecursos pasan por la
  misma política básica.
- Chromium se ejecuta headless, sin descargas ni persistencia de cookies.
- La política de red no es un sandbox endurecido; no se deben visitar sitios
  privados ni introducir secretos en el prompt.
- La evidencia demuestra qué se visitó y qué texto se observó, no que el
  contenido sea cierto.

Instalación del navegador en un entorno nuevo:

```bash
make browser-install
```

## Despliegue en Render

El repositorio incluye `Dockerfile`, `render.yaml` y `requirements.txt` para un
servicio Docker con Blender 4.3.2 y Chromium headless. La guía completa está en
[`docs/PUBLICAR_RENDER.md`](docs/PUBLICAR_RENDER.md). El plan free usa disco
efímero; para conservar episodios entre despliegues se necesita un disco
compatible montado en `/var/data`.
