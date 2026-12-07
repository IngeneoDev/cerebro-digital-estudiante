# Bitácora del Estudiante v0

## F0 — Entorno y repositorio

- Estado: completado.
- Se creó la estructura del repositorio, `pyproject.toml`, `Makefile`, `.env.example`, `.gitignore`, README y pruebas de contrato del entorno.
- Entorno medido: Python 3.13.18, NumPy 2.5.5, scikit-learn 1.9.1, pytest 9.2.0, Brian2 2.11.0, g++ 14.2.0 y Blender 4.3.2; CPU lógica reportada: 2.
- `make check`: 6 pruebas aprobadas en 7.60 s.
- `make bench`: generó `results/f0_environment.csv` con 9 métricas. Blender headless respondió en 1.281582659 s.
- Brian2: el primer intento falló porque `StatelessMonitor` no se exporta en Brian2 2.11; se sustituyó por `StateMonitor` tras verificar su firma.
- El segundo intento falló porque el dispositivo por defecto no acepta `codegen.target=cpp`; se cambió a `cpp_standalone`, verificado y ejecutado en CPU.
- El tercer intento falló solo dentro de pytest porque el subproceso heredaba un entorno vacío y `g++` no encontraba `cc1plus`; el test ahora hereda `os.environ` y expone stdout/stderr en caso de error.
- Resultado final del smoke test Brian2: una red de 1 ms simulados produjo 1 espiga; compilación y ejecución standalone tomaron 4.987232 s de pared.
- Todas las cifras anteriores salen de `bench/environment_bench.py`, `src/estudiante/brian2_smoke.py` y la salida reproducible de `make check`.

## F1 — Reproducción cualitativa del modelo de Shiu

- Estado: completado con alcance reducido declarado.
- Se verificaron y clonaron los repositorios `philshiu/Drosophila_brain_model` (HEAD `91bdd1e7dcf193f3e7ca5a8933497fcef63b7960`) y `rmorey/drosophila_brain_model` (HEAD `3d41094a71ad11eb44f77492fdafdc2ef9e94b9b`).
- El dataset 630 contiene 127.400 neuronas y 14.687.178 sinapsis; los índices presinápticos y postsinápticos cubren 0–127.399.
- La carga completa del parquet con pandas fue killed por memoria. Se sustituyó por lectura por lotes con PyArrow; no se repitió la carga completa.
- Se implementó `src/estudiante/flywire.py` para extraer un subcircuito inducido bidireccional de N saltos y se añadieron tests con grafo sintético.
- El subcircuito de 2 saltos alrededor de las 21 neuronas azucareras del notebook y MN9 contiene 19.165 neuronas y 2.075.068 aristas.
- Se implementó `bench/f1_shiu.py` con las ecuaciones, constantes, pesos y procedimiento de activación/silenciamiento originales; usa Brian2 `cpp_standalone` en CPU.
- Reproducción ejecutada con 200 ms simulados, una prueba por condición y semilla 0. Control: 0 espigas. Activación: 153,571429 Hz media en neuronas azucareras y 90 Hz en MN9.
- Silenciamiento individual de las 3 neuronas más activas, como en el notebook: MN9 quedó en 80, 75 y 110 Hz; al menos una (75 Hz) redujo la respuesta respecto de la activación (90 Hz).
- Coste CPU por segundo simulado en la ejecución final: 2,476328 s (control), 3,347947 s (activación) y 3,241915–3,647179 s (silenciamientos). El muro por condición fue 5,644854–12,200427 s.
- `make check`: 8 pruebas aprobadas en 8,48 s. `make bench`: 13 métricas de entorno.
- Límite explícito: no se reprodujo el experimento completo de 30 pruebas ni la ventana original de 1000 ms; la coincidencia es cualitativa y acotada al subcircuito de 2 saltos. Las cifras están en `results/f1_shiu_*.csv` y `results/f1_verification.csv`.

## F2 — Núcleo lite NumPy

- Estado: completado.
- Se implementó `encode.py` con hashing determinista de firma a 256 canales PN y normalización L2.
- Se implementó `core_lite.py`: 2.000 KC, proyección dispersa PN→KC, código top-k, 16 MBON, 4 compartimentos DAN, depresión multiplicativa y recuperación exponencial hacia `w0`.
- Configuración final: 8 KC activas por patrón, 16 PN por KC, `eta=0.6`, `tau_kc=20 ms`, `tau_rec=5000 ms` y temperatura logística 0,5.
- `make check`: 15 pruebas aprobadas en 8,49 s. La primera ejecución tuvo un error de sintaxis en un nombre de test; se corrigió antes de medir.
- `make f2` evaluó 5 semillas. La valencia inicial fue 0,5; tras castigar el patrón A bajó a 0,231475217; el patrón B permaneció exactamente en 0,5 con solapamiento KC=0.
- Tras 25.000 ms sin refuerzo, la valencia de A se recuperó a 0,497978627. La curva intermedia fue 0,235729214 a 100 ms, 0,252409066 a 500 ms, 0,272400588 a 1000 ms y 0,391394248 a 5000 ms.
- Latencia de consulta en 5 semillas: media 0,469919–0,506748 ms; p95 0,504773–0,563133 ms. Castigo: 1,026619–1,056841 ms.
- El gráfico inicial usaba symlog y mostraba décadas negativas artificiales; se cambió a escala lineal y se regeneró.
- Verificación: castigo negativo, recuperación neutral, patrón distinto no contaminado y códigos de prueba disjuntos; todos PASS en `results/f2_verification.csv`.

## F3 — Subcircuito spiking FlyWire

- Estado: completado.
- Se verificó `flyconnectome/flywire_annotations` y se usó la etiqueta v1.1.0 (commit `df6bb13`), documentada como basada en FlyWire 630; no se mezclaron las anotaciones actuales 783.
- Conteos anotados: 5.177 KC (2.580 izquierdas y 2.597 derechas), 97 MBON y 326 DAN. Las PN directas a KC son 319 neuronas `ALPN` con 27.845 aristas; no hay aristas directas desde la clase `olfactory`.
- Selección por conectividad real: 319 PN, 5.177 KC, 96 MBON y 323 DAN; subcircuito inducido de 5.915 neuronas y 537.020 sinapsis. Los componentes conectados DAN→MBON produjeron 2 compartimentos.
- Se implementó `fb_subcircuit.py` y tests sintéticos de selección y compartimentos.
- Se implementó `core_spiking.py` con Brian2 Cython runtime, `PoissonGroup` de PN, LIF, traza KC de 20 ms, DAN de 100 ms, depresión `w -= eta*dan*kc_trace*w` y recuperación `dw/dt=(w0-w)/5000ms`.
- La primera red con toda la recurrencia no redujo A y añadió ruido. La alternativa fue conservar solo la vía canónica PN→KC, KC→MBON, DAN→MBON y feedback MBON→DAN; el subcircuito completo queda disponible para inspección.
- La calibración logística falló dos veces por pendiente extrema. Se documentó el bloqueo y se propuso regularización fuerte `C=0.001` más anclaje de la tasa basal a valencia 0,5; la alternativa pasó.
- Benchmark final: 200 ms, 21 repeticiones por condición. A basal 31,904762 Hz; tras castigo DAN 0, 0 Hz; tras recuperación, 22,380952 Hz. B (soporte PN disjunto) pasó de 69,761905 a 59,047619 Hz.
- Valencia final: A inicial 0,5; A castigado 0,123541533; A recuperado 0,357812955; B antes 0,910914722 y después 0,841159041 (Δ0,070756, dentro del límite de no contaminación).
- Latencia: primera consulta 4,855254 s por compilación; p95 cálida 328,158373 ms, dentro del presupuesto de 2 s.
- `make check`: 19 pruebas aprobadas en 13,16 s. `make f3`: las cinco verificaciones PASAN.
- Los resultados completos están en `results/f3_samples.csv`, `results/f3_subcircuit.csv`, `results/f3_spiking.csv`, `results/f3_verification.csv` y `results/f3_spiking.png`.

## F4 — Memoria, protocolo, neuromoduladores y backends

- Estado: completado.
- Se implementó `protocol.py` con mensajes JSON `CONSULTA`, `RESPUESTA`, `REGISTRO`, `DUDA` y `CORRECCION`; valida rangos, presupuesto de respuesta y rechaza campos de cuerpo/HTML/carga privada.
- Se implementó `memory.py` con el esquema SQLite de la sección 5: tareas, episodios, lecciones, neuromoduladores y runs; incluye índices por tarea y firma.
- Se implementó `neuromod.py` con dopamina, serotonina, noradrenalina y acetilcolina como variables de control; effects de plasticidad, verificación, recuperación de evidencia y ganancia de escritura.
- Se implementaron cinco backends detrás de `BaseBackend`: C0 maestro solo, C1 exacto + embedding, C2 Naive Bayes, C3 núcleo lite y C4 núcleo spiking.
- La fachada `api.Estudiante` expone `consult`, `record`, `ask` y `correct`; cambiar de backend es el parámetro `backend="C0"`–`"C4"`.
- Un registro sin `verified_by_retry=True` se guarda como hipótesis y no activa plasticidad; solo episodios verificados crean lecciones verificadas.
- `make check`: 30 pruebas aprobadas en 12,50 s. El primer fallo fue un test que esperaba verificación tras una sola actualización HT5; se corrigió el escenario a una racha de cinco fallos.
- Las pruebas de contrato cubren los cinco backends, serialización, privacidad, persistencia SQLite, corrección de causas y exclusión de plasticidad no verificada.

## F5 — Entornos y verificadores

- Estado: completado.
- Se añadieron Gmail simulado de solo lectura, filesystem confinado, utilidades Python y ejecutor Blender headless.
- Se implementaron T01–T10 con tres variantes por tarea (`variants.yaml`) y verificadores automáticos.
- `make f5`: 30/30 casos aprobados. Los tiempos de la ejecución final van de 0,268 ms (T10) a 1485,899 ms (T06).
- La primera suite tuvo 24/30: T06 falló por EGL en Eevee y T07 por un verificador que exigía cero vértices. Se cambió T06 a Cycles CPU sin denoise y T07 al criterio correcto >50 vértices.
- Gmail no usa red ni credenciales; T01–T03 requieren muestras humanas pendientes y así quedan marcadas en los resultados.
- `make check`: 34 pruebas aprobadas en 16,34 s. Artefactos: `results/runs.json`, `results/runs.csv`, `results/benchmark.sqlite`, `results/tasks/`.

## F6 — Benchmark A/B C0–C4

- Estado: completado.
- Se implementó un maestro simulado con planes arriesgados y seguros para T01–T10; todas las v1 entrenan, v2/v3 evalúan transferencia y el orden de tareas varía por semilla.
- Se miden éxito, intentos, errores repetidos, tokens estimados, latencia de consulta y tamaño SQLite durante 3 semillas.
- `make bench` ejecuta `bench/run_bench.py` y `bench/analyze.py`; el antiguo benchmark de entorno queda como `make env`.
- C3 obtuvo 1,000 de éxito, 1,100 intentos en v2 y 1,033 en v3; errores repetidos 1,000 y 0,333 por semilla. Frente a C2, la reducción fue 88,9 % y 96,0 %.
- C3 tuvo p95 máximo de 3,715807 ms y cumplió la regla ≥20 % en las tres semillas.
- C4 se calibró con la secuencia F3 y 21 repeticiones. Semillas 0 y 1 elegibles; semilla 2 falló porque la tasa pasó de 55,000 a 253,571 Hz tras el castigo.
- En las semillas elegibles C4 mantuvo 10 errores repetidos y 2 intentos por tarea, con p95 de 318,714/312,941 ms; no mostró transferencia.
- Artefactos finales: `results/f6_runs.csv`, `results/f6_c4_calibration.csv`, `results/f6_summary.csv`, `results/f6_decision.json`, `results/f6_config.json` y `results/f6_summary.png`.

## F7 — Informe y decisión

- Estado: completado.
- Se escribió `REPORT.md` con diseño, tabla de métricas, regla de decisión, calibración C4, límites y próximo paso recomendado.
- Decisión: **gana C3**; C4 queda **no evaluable** por calibración reproducible en solo 2/3 semillas.
- `make check`: 37 pruebas aprobadas en 15,00 s.
- Se eliminaron artefactos exploratorios `cycles_test.png` y `results/f5_fix/`; las bases F6 quedan ignoradas y se regeneran con `make bench`.

## Consola web — vista previa del cerebro

- Estado: completada para vista previa.
- Se añadió Flask, `webapp.py`, `src/estudiante/web_service.py` y una interfaz inline sin recursos externos.
- La experiencia permite pedir tareas T01–T10, elegir variante y plan seguro/arriesgado, ejecutar el verificador, inyectar errores docentes simulados, corregir causas y ver métricas en vivo.
- C3 es el backend por defecto; C0–C2 se pueden seleccionar. C4 no se expone por su calibración no reproducible.
- La memoria SQLite persiste en `data/web/`; al reiniciar, C3 reconstruye su estado reproduciendo los episodios verificados en orden.
- El panel muestra éxito, lecciones verificadas, errores repetidos, reducción frente a C0, p95, memoria, neuromoduladores y contexto científico F6.
- `make check`: 40 pruebas aprobadas en 14,19 s.
- Se añadió `/brain3d`: representación 3D macroscópica interactiva del cerebro funcional PN→KC→MBON→DAN, con etiquetas, pulsos animados, neuromodulación en vivo y botones para enseñar fallos o reforzar planes.
- La vista 3D usa Canvas 2D con proyección 3D propia y no depende de recursos externos, por lo que funciona dentro de la vista previa sandbox.
- Se detectó y corrigió un error de concurrencia: SQLite quedaba ligado al hilo de la primera petición. `Memory` ahora usa `check_same_thread=False` bajo el bloqueo del servicio; 12 peticiones HTTP concurrentes devolvieron 200.
- `make check`: 41 pruebas aprobadas en 13,48 s.

## T11 · Thor y córtex digital hipotético

- Añadida T11: avatar nórdico procedural con tres variantes, materiales PBR,
  cámara, luces, capa con espesor y verificador de malla/render.
- Añadido `cortical_hypothesis.py`: seis regiones virtuales con crecimiento
  condicionado a evidencia verificada y avisos explícitos de no validación
  biológica ni equivalencia anatómica.
- Añadida `/cortex3d`: visualización interactiva, eventos docentes y descargas
  del PNG y `.blend`; la consola principal incorpora T11 y enlace.
- Documentadas fuentes y límites en `docs/CORTEX_T11.md`.

### T11 · clase visible y evidencia de aprendizaje

- Añadida `/thor`: PNG real destacado y clase guiada de seis pasos con pausa,
  repetición, bitácora y evidencia final.
- Añadidos `/api/preview` y `/api/thor-evidence`: consulta no mutante y
  comparación del núcleo real con uno virgen, incluidas KC activas, firmas,
  valencias y número de sinapsis modificadas.
- La consola principal y `/cortex3d` ahora enlazan directamente a la clase y
  muestran el avatar.
- Corregido un cierre de función que impedía validar el JavaScript de `/cortex3d`.

### Consola en modo docente en vivo

- La consola principal abre con la tarea de Thor asignada, de solo lectura, y
  con el botón de ejecución manual desactivado.
- La primera visita de cada pestaña ejecuta automáticamente T11 en C3; las
  recargas posteriores conservan el resultado sin duplicar episodios.
- Nuevo panel “Resultado del Estudiante”: PNG real, estado, episodio, objetos,
  materiales, resolución, latencia, verificaciones y descargas.
- El panel muestra espera durante Blender y se rellena con el entregable real al
  terminar; el flujo docente→cerebro→entorno y las métricas se mantienen.

### T12 · CR7 y consola sin Notion

- Descartado el canal externo de Notion por decisión del usuario.
- Añadida T12: futbolista procedural estilizado con tres variantes de vestimenta,
  dorsal 7, rostro, botas y balón; 43 objetos y 12 materiales en la variante local.
- La consola principal asigna CR7, ejecuta Blender automáticamente una vez por
  pestaña y mantiene desactivado el botón manual.
- El panel de resultado muestra ahora el PNG real de CR7 y sus verificaciones;
  Thor sigue disponible en `/thor` y en el catálogo.

### T12 · referencia fotográfica y switch de modo

- Añadida foto de referencia de Portugal/EURO 2024 con atribución a Getty Images
  en `static/references/`; se usa solo como referencia visual del estudio.
- La variante de retrato cambia a brazos cruzados y pantalón verde, con escudo
  estilizado, rostro y proporciones revisadas. El verificador compara paleta HSV
  y marca explícitamente `identity_verified=False`.
- La consola cambia “Tarea asignada por el docente” por “Prompt” y añade switch
  OFF/Estudiante y ON/Maestro.
- ON guarda el prompt en una bandeja local y no ejecuta: el servidor no puede
  notificar automáticamente a este chat. OFF ejecuta Blender directamente.
- El resultado muestra foto real y render lado a lado, con métrica de paleta y
  descargas.

### Comparativa Maestro vs Estudiante con revelado explícito

- Añadido `static/maestro/cr7_maestro.png`: referencia visual conceptual del
  maestro generada con IA a partir de la foto de Portugal; no es una malla 3D.
- La consola muestra Maestro vs Estudiante y oculta inicialmente el resultado del
  Estudiante.
- “Hacer tarea Estudiante” ejecuta y revela; “Mostrar aprendizaje Estudiante”
  revela el último render sin ejecutar una tarea nueva.
- Añadidas pruebas de ruta, presencia de la comparativa y servicio del recurso
  del maestro.

### Cerebro maestro LLM y calificación del comandante

- Añadido `master_llm.py` con proveedores OpenAI, Anthropic y Gemini, envío de la
  foto real, validación básica del script y ejecución Blender headless.
- Añadida configuración web de proveedor/modelo/API key; la clave se guarda en
  `data/web/config/master.json` y no se expone por la API.
- Añadidas tablas SQLite `master_runs` y `feedback`, con endpoints de ejecución,
  estado y calificación.
- El switch ON ejecuta al Maestro; OFF ejecuta al Estudiante. El resultado del
  Estudiante sigue oculto hasta el botón correspondiente.
- Like/Dislike son independientes para Maestro y Estudiante. Solo los maestros
  con Like se copian como `teacher_reference.py` y se incorporan a la firma del
  episodio del Estudiante.
- La imagen conceptual previa del maestro queda como recurso visual, no como
  resultado de una ejecución LLM.

### Edición directa de CR7 por el agente maestro

- Reeditada T12 por el agente maestro sin API externa: 88 objetos y 17 materiales.
- Añadidos rostro con mandíbula, ojos e iris, labios, cejas, cabello y orejas;
  torso y extremidades con loft/subdivisión, tejido con bump, escudo detallado,
  puños, calcetas blancas con banda roja, botas con suela y tacos.
- La pose de brazos cruzados y la paleta se mantienen alineadas con el retrato.
- La similitud de paleta HSV subió a 0,70; sigue sin ser una verificación de
  identidad facial.

### Separación explícita: foto, Maestro y Estudiante

- La comparación ahora muestra tres paneles: foto original, render del Maestro y
  render del Estudiante, con descargas PNG/.blend independientes para ambos.
- El Maestro sin API se ejecuta en `workspaces/MASTER/T12/T12_v1`; el Estudiante
  sigue en `workspaces/C3/T12/T12_v1`. No se edita la fotografía original.
- Añadida la ruta `/api/master/agent` y la fuente `agent_master` en el estado.
- Corregida la metadata del editor para que cada ejecución identifique su origen.

### T13 · Enseñar investigación web al cerebro Estudiante

- Añadida dependencia Playwright 1.65 y Chromium headless 159 instalado.
- Nueva tarea T13 con variantes de una, dos o tres fuentes.
- Navegación HTTP/S real con política contra direcciones privadas, extracción
  determinista de texto/enlaces, capturas y hashes SHA256.
- Añadidas verificaciones de integridad, evidencia JSON descargable y panel de
  investigación en la consola.
- La ejecución usa `browser.research/open_read_evidence`, consulta C3 y registra
  episodio/lección; el córtex y la memoria SQLite incluyen estos episodios.
- Prueba real de humo: `https://example.com` cargada con Playwright, título
  “Example Domain”, 911 caracteres y evidencia verificada.
- Validación final: 56 pruebas superadas y JavaScript sin errores de sintaxis.
- Prueba de extremo a extremo con Playwright sobre la consola: T13 ejecutó
  `https://example.com`, episodio #21, HTTP 200, 911 caracteres, 8 KC activas,
  riesgo 0,500 y evidencia JSON visible. No se observaron errores de JavaScript.
- Captura de la consola guardada en `results/t13_consola.png`.

### CR7 · lección de calidad y refuerzo positivo del Estudiante

- El episodio #22 fue un fallo real, no simulado: paleta 0,70, rojo 2,4 % y
  verde 2,1 %. El núcleo C3 deprimió las KC→MBON de la firma.
- Añadidas puertas de calidad para T12 v1: paleta ≥0,72, rojo ≥8 % y verde ≥3 %.
- Reeditada la escena: cámara de retrato cercano, cabeza adulta, mejillas sin
  volúmenes infantiles, cabello con mechones, brazos cruzados a distintas alturas,
  cuello en V, colores calibrados con la foto y gestión de color Standard.
- El episodio #23 pasó con paleta 0,8503, rojo 13,17 % y verde 9,45 %; 91 objetos
  y 18 materiales. Maestro y Estudiante se renderizaron de forma independiente.
- Añadido `LiteCore.reinforce`: el éxito verificado potencia KC→MBON con una
  ganancia menor que el castigo. Tras la corrección, el riesgo de la firma bajó
  a 0,379 y se modificaron 252 sinapsis respecto de un núcleo virgen.
- Comparativa guardada en `results/cr7_foto_antes_despues.png`.

### Corrección del build en Render

- El primer build falló en la etapa `blender-builder` porque `tar -xJf` necesitaba
  `xz-utils` y solo estaba instalado en la etapa final.
- Añadido `xz-utils` a la etapa que descarga y descomprime Blender 4.3.2.

- Corregidos además los nombres de paquetes de Debian 13: `libxrandr2` y las
  variantes `t64` de GLib, ATK, CUPS y ALSA. La lista completa se validó con
  `apt-get -s install` sobre Debian 13.

### Sincronización en vivo, errores operativos y entrega de resultados

- Reproducido el fallo de "Hacer tarea Estudiante": el detector de palabras
  clave cambiaba T12 por T04 porque el prompt de CR7 menciona "Blender". La
  ejecución real era correcta, pero entregaba `scene.json` en vez de `cr7.png`.
- Corregida la prioridad de detección (T13, T12, T11 antes de tareas genéricas)
  y eliminada la redetección al enviar: ahora se respeta la tarea seleccionada.
- Añadidos trabajos en segundo plano (`POST /api/run/start`,
  `GET /api/jobs/<run_id>`) para que la web no dependa de una petición larga.
- Nueva tabla SQLite `learning_steps`: persiste prompt, preflight, dependencias,
  URLs, consulta cerebral, comandos, navegador, verificación, episodio,
  plasticidad y entregable.
- Añadido `GET /api/sync` y panel "Sincronización en vivo" con refresco periódico.
- Blender registra el comando headless, returncode, STDOUT/STDERR y tiempo.
  Playwright registra importación, ejecutable de Chromium, arranque, cada página,
  HTTP, texto, capturas y hash de evidencia.
- Clasificados errores reales: Playwright/Chromium/Blender ausentes, comando no
  encontrado, timeout, permisos, DNS, política de URL, salida inválida y fallo
  de verificación. Cada clase alimenta una lección verificada y el castigo C3.
- La firma de acción incluye capacidades reales del entorno; si la misma
  dependencia sigue ausente, el segundo intento consulta el riesgo aprendido.
- Todas las tareas entregan un artefacto. T01 genera `summary.json` sin cuerpos
  de correo; T08 genera su árbol; T12/T13 mantienen PNG/.blend/evidencia.
- Añadida sincronización idempotente de dos incidentes reales del agente en
  Render: `xz-utils` ausente y nombres de paquetes incorrectos en Debian 13,
  junto con sus correcciones verificadas.
- Prueba E2E T12: la tarea permaneció en T12, renderizó `cr7.png`, mostró 57
  pasos y no tuvo errores JavaScript. Captura: `results/sync_cr7_ui.png`.
- Prueba E2E T13: abrió `https://example.com`, guardó evidencia y mostró 83
  pasos sin errores JavaScript. Captura: `results/sync_t13_ui.png`.
- Suite final de esta fase: 62 pruebas superadas en 160,54 s. Incluye trabajo
  en segundo plano, artefactos, clasificación de dependencias, reconocimiento
  del segundo fallo, sincronización idempotente y rutas web.

### Demostración contra el cerebro online de Render

- Ejecutado un prompt T12 real contra `estudiante-cerebro-aprendiz.onrender.com`.
- El cerebro online detectó un fallo real: Blender superó 180 s con 48 samples en
  la CPU gratuita. Episodio #5, clase `command_timeout`, riesgo 0,500 → 0,741 y
  128 sinapsis modificadas. Evidencia: `results/render_t12_demo.json`.
- Corregido el encolado para aceptar `prompt` además de `instruction`; antes la
  API recibía el trabajo pero guardaba el texto del prompt vacío.
- Reducidos los samples de T12 a 16. Render local: 10,71 s, 91 objetos,
  18 materiales, paleta 0,8503 y 12/12 comprobaciones; la calidad visual se
  mantuvo y el PNG sigue siendo 640×720.
- Añadido el timeout real de T12 como tercera lección permanente del agente.
  La sincronización idempotente lo recupera tras un redeploy aunque el disco
  efímero de Render se reinicie.

### API de cerebro compartido para múltiples LLMs

- Añadida la tabla `contributions` con procedencia agente/modelo, prompt,
  evidencia y `external_id` idempotente.
- Nuevos endpoints: `/api/brain/capabilities`, `/api/brain/snapshot`,
  `/api/brain/consult`, `/api/brain/teach`, `/api/brain/expertise`,
  `/api/brain/handoff` y `/api/brain/handoff.md`.
- Autenticación opcional recomendada con `ESTUDIANTE_BRAIN_TOKEN` y header
  `Authorization: Bearer`; sin token se mantiene el modo demostración.
- La consola muestra los agentes que han aportado episodios.
- Guía completa y prompt de conexión para Grok/Gemini en
  `docs/API_CEREBRO_MULTI_LLM.md`.
- Copia previa del cerebro online guardada en
  `results/render_brain_backup_pre_multillm.json` para restaurarla tras el
  redespliegue y no perder las lecciones T12/T13.
- Suite final: 64 pruebas superadas en 103,12 s.
