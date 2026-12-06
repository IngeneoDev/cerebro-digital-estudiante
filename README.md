# Estudiante v0

Repositorio de construcción y evaluación del Estudiante v0 descrito en el documento
“Proyecto Estudiante: cerebro aprendiz con núcleo de conectoma” (v0.1, 2026-12-06).

## Estado

- Fase actual: **F0 — entorno y repositorio**.
- Solo CPU. No se instalan CUDA ni pesos de LLM.
- Las métricas se generan con scripts reproducibles en `bench/` y se guardan en `results/`.

## Uso

```bash
make install
make check
make bench
```

`make check` ejecuta los tests de entorno, incluido un smoke test de Brian2 con
codegen C++ y una comprobación de Blender en modo sin interfaz.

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
