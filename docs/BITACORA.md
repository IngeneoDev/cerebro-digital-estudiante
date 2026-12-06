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
