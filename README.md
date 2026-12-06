# Estudiante v0

Repositorio de construcción y evaluación del Estudiante v0 descrito en el documento
“Proyecto Estudiante: cerebro aprendiz con núcleo de conectoma” (v0.1, 2026-12-06).

## Estado

- Fase actual: **F4 completada; F5 — entornos y verificadores** pendiente de inicio.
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
```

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

## Estructura

```text
src/estudiante/   librería
envs/             entornos Gmail, Blender, filesystem y Python
tasks/            tareas T01–T10
bench/            benchmarks reproducibles
tests/            tests
results/          CSV y gráficos generados
docs/BITACORA.md  bitácora por fase
data/             datos FlyWire/Shiu (no versionados)
```

## Seguridad

Las credenciales van en `.env`, que está ignorado por Git. El Estudiante no guarda
cuerpos de correos ni entrena pesos con salidas de proveedores LLM.
