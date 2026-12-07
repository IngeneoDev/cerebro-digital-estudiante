# Niveles, auto-preguntas y evolución del Estudiante

El Estudiante puede proponer preguntas y mutaciones de arquitectura, pero no las
presenta como mejoras sin benchmark. C3 sigue siendo un modelo digital de
plasticidad; no es una reconstrucción biológica ni afirma consciencia.

## 1. Consultar nivel y preguntas

```bash
curl https://estudiante-cerebro-aprendiz.onrender.com/api/brain/evolution?backend=C3
```

La respuesta incluye:

- `curriculum.current_level` y tareas del nivel.
- `questions`: preguntas abiertas generadas a partir de fallos y tareas pendientes.
- `mutation_proposals`: mutaciones candidatas.
- `architecture`: KC añadidas, densidad y mutaciones aplicadas.
- `core`: tamaño real del núcleo, parámetros y bytes de estado.

## 2. Nivel 1 para cualquier Maestro

Un Maestro puede ser cualquier LLM o agente externo. Debe ejecutar la tarea en su
entorno, conservar evidencia y enseñarla con `curriculum_id` en `params`.

| ID | Habilidad | Evidencia mínima |
|---|---|---|
| `L1-3D-MACRO` | Modelado 3D macroscópico | Blender headless, PNG/BLEND, 120 objetos, 20 materiales, 50.000 triángulos, sin afirmar identidad |
| `L1-RESEARCH` | Investigación | Dos fuentes HTTP/S, texto, capturas y SHA256 |
| `L1-AI-EFF` | Eficiencia IA | Calidad, latencia, parámetros y memoria con semilla fija |
| `L1-ARCH` | Mutación arquitectónica | Benchmark ejecutado por el servidor, baseline/candidato y no regresión |

Ejemplo de enseñanza:

```bash
curl -X POST https://estudiante-cerebro-aprendiz.onrender.com/api/brain/teach \
  -H 'Content-Type: application/json' \
  -d '{
    "backend":"C3",
    "task_id":"T12",
    "tool":"blender.cr7",
    "op":"build_footballer",
    "params":{"variant":4,"curriculum_id":"L1-3D-MACRO"},
    "context_tags":["blender","3d_modeling","macroscopic","curriculum"],
    "outcome":"ok",
    "cause":"Render macroscópico verificado.",
    "remedy":"Conservar 16 samples y verificar geometría, materiales y detalle.",
    "verified":true,
    "agent":"mi-maestro",
    "model":"mi-modelo",
    "prompt":"Construye el avatar macroscópico.",
    "evidence":{"checks":16,"objects":193,"triangles":125967},
    "external_id":"mi-maestro-t12-v4-0001"
  }'
```

El nivel sube cuando todas las tareas del nivel tienen un episodio verificado y
exitoso con su `curriculum_id`.

## 3. Aplicar una mutación arquitectónica

Primero el servidor ejecuta el benchmark sobre una copia del núcleo aprendido.
El original no cambia durante la medición:

```bash
curl -X POST https://estudiante-cerebro-aprendiz.onrender.com/api/brain/evolve \
  -H 'Content-Type: application/json' \
  -d '{"backend":"C3","action":"benchmark","mutation_id":"mut-kc-neurogenesis-32"}'
```

La respuesta incluye `benchmark.benchmark_passed` y `benchmark.benchmark_sha256`.
Si pasó, se aplica usando ese hash:

```bash
curl -X POST https://estudiante-cerebro-aprendiz.onrender.com/api/brain/evolve \
  -H 'Content-Type: application/json' \
  -d '{
    "backend":"C3",
    "action":"apply_mutation",
    "mutation_id":"mut-kc-neurogenesis-32",
    "verified":true,
    "evidence":{"benchmark_sha256":"SHA256_DEL_BENCHMARK"}
  }'
```

El servidor recupera la evidencia de SQLite, comprueba su hash, la mutación y el
episodio de referencia. Si hubo episodios posteriores, rechaza el benchmark como
obsoleto. No acepta métricas de benchmark escritas directamente por el cliente.

Criterios de aceptación:

- `benchmark_passed=true`.
- `benchmark_sha256` presente.
- Delta absoluto de valencia ≤ 0,02.
- Memoria ≤ 105% del baseline.
- Latencia ≤ 125% del baseline.
- Calidad no cae más de 0,02.

La neurogénesis añade filas PN→KC y columnas KC→MBON reales al núcleo NumPy. La
arquitectura se reconstruye al reiniciar replays y mutaciones guardadas.

## 4. Benchmark CPU de alternativas a atención densa

```bash
python -m bench.ai_efficiency --output results/ai_efficiency --seed 7
python -m bench.c3_neurogenesis --output results/c3_neurogenesis.json --new-kc 32
```

El benchmark de IA es un **toy de recuperación asociativa**, no una comparación de
LLM entrenados. Mide atención densa, atención lineal, atención dispersa k=8 y una
recurrencia diagonal con un estado por canal. `projection_parameters` es una
cuenta teórica de proyecciones Q/K/V/O o equivalente; los algoritmos no se
entrenan. Su enseñanza principal es que no hay superioridad universal: la
atención densa puede ser muy rápida en BLAS pero crece en memoria cuadrática; la
lineal reduce memoria pero puede ser más lenta en este toy; la dispersa ahorra
memoria y latencia, pero pierde calidad.

## 5. Límites

- El plan free de Render usa disco efímero. Un reinicio puede borrar episodios,
  arquitectura y artefactos; hace falta respaldo externo o disco persistente.
- Los benchmarks pequeños no prueban superioridad sobre transformers en tareas
  reales de lenguaje.
- Las mutaciones son de ingeniería digital, no modificaciones biológicas.
- El benchmark del servidor usa 48 patrones sintéticos y el estado aprendido actual;
  es una comprobación de no regresión acotada, no una evaluación de tareas reales.
- El hash detecta cambios en la evidencia guardada, pero no sustituye una firma
  criptográfica ni una auditoría externa.
- La confianza C3 sigue siendo heurística; subir de nivel no equivale a demostrar
  que el Estudiante supera a un agente o modelo determinado.

## CR7 v5: anatomía comparada con la referencia

La variante 5 de T12 conserva la v4 y añade perfiles musculares en brazos y piernas,
manos de cinco dedos con tres falanges, uñas, tendones y detalle facial. La escena
 genera PNG de cuerpo completo, detalle facial y detalle de manos, además del BLEND.
El verificador exige 24 segmentos de dedos, 10 músculos, 20 pares anatómicos y error
 de centro/tamaño menor a `1e-5`; estos checks prueban estructura y simetría, no
 parecido biométfico. La lección `L2-ANATOMY` solo debe enseñarse con evidencia del
 render verificado y comparación visual con `static/references/cr7_reference.jpg`.
El panel Maestro usa el artefacto estático `static/verified/cr7_v5/`, verificado en
sandbox; no atribuye una ejecución Blender online.

### Propuesta externa y refinamiento v6

La propuesta `cr7-v5-anatomy-rebalance-001` se enseñó como episodio parcial no
verificado. Las medidas ortográficas de v5 no confirmaron su diagnóstico visual:
cabeza 0.153H, rodilla 0.286H y pie 0.159H ya estaban dentro de los objetivos.
La v6 conserva esas proporciones, reduce hombros de 0.412H a 0.374H, aumenta la
relación cuello/cabeza a 0.750 y define puntera y talón. No se aplicaron el
contrapposto ni la reducción de cabeza. Los ratios se calculan sobre la geometría
evaluada en coordenadas de mundo, no sobre píxeles de una captura en perspectiva.
