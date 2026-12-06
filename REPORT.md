# Informe de decisión — Estudiante v0

## Decisión

**El núcleo bio lite (C3) gana la comparación.** Frente a la mejor línea base,
C2, reduce los errores repetidos un **88,9 % en v2** y un **96,0 % en v3**, con
un p95 de consulta de **3,716 ms**. La mejora se repite en las tres semillas.
**C4 no es evaluable** porque solo supera la calibración en 2 de 3 semillas; en
las semillas elegibles no muestra transferencia y repite todas las clases de
error.

La recomendación es continuar con **C3** y mantener C4 como línea experimental,
no como backend recomendado.

## Diseño

- Población: 10 tareas (T01–T10), variantes v2 y v3, tres semillas (0, 1, 2).
- Entrenamiento: todas las v1; después se evalúan v2 y v3.
- Maestro simulado: intenta primero el plan arriesgado salvo que la memoria
  devuelva riesgo ≥ 0,55; tras un fallo reintenta con el plan seguro.
- Error repetido: misma clase de error y similitud coseno de firma ≥ 0,65.
- Métricas: éxito, intentos, errores repetidos, tokens estimados, latencia de
  consulta y tamaño de la base SQLite.
- C4: calibración con la secuencia F3 y 21 repeticiones por condición. Se exige
  reducción de tasa tras castigo, finitud y ausencia de explosión en el patrón
  de control.

## Resultados

Valores medios entre semillas; `err. rep.` es el número de errores repetidos por
semilla (10 tareas).

| Condición | Variante | Éxito | Intentos | Err. rep. | Tokens | p95 consulta | Memoria |
|---|---:|---:|---:|---:|---:|---:|---:|
| C0 | v2 | 1,000 | 2,000 | 10,000 | 300,0 | 2,740 ms | 36.864 B |
| C0 | v3 | 1,000 | 2,000 | 10,000 | 300,0 | 3,340 ms | 36.864 B |
| C1 | v2 | 1,000 | 1,933 | 9,333 | 288,0 | 3,949 ms | 143.360 B |
| C1 | v3 | 1,000 | 1,867 | 8,667 | 276,0 | 5,822 ms | 143.360 B |
| C2 | v2 | 1,000 | 1,900 | 9,000 | 282,0 | 10,065 ms | 143.360 B |
| C2 | v3 | 1,000 | 1,833 | 8,333 | 270,0 | 6,832 ms | 143.360 B |
| **C3** | **v2** | **1,000** | **1,100** | **1,000** | **138,0** | **2,908 ms** | **114.688 B** |
| **C3** | **v3** | **1,000** | **1,033** | **0,333** | **126,0** | **3,716 ms** | **114.688 B** |
| C4 | v2 | 1,000 | 2,000 | 10,000 | 300,0 | 318,714 ms | 143.360 B |
| C4 | v3 | 1,000 | 2,000 | 10,000 | 300,0 | 312,941 ms | 143.360 B |

C4 se muestra solo como diagnóstico: sus cifras proceden de las semillas 0 y 1.
La semilla 2 no es elegible.

### Regla de decisión

- Mejor línea base: **C2**.
- C3 v2: `(9,000 − 1,000) / 9,000 = 88,9 %`.
- C3 v3: `(8,333 − 0,333) / 8,333 = 96,0 %`.
- C3 p95 máximo: **3,715807 ms ≤ 5.000 ms**.
- Las tres semillas cumplen la reducción ≥ 20 % en v2 y v3.
- Resultado: **C3 gana**.

### C4: calibración y límite

| Semilla | Elegible | Basal A | A castigado | A recuperado | B basal | B castigado |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | sí | 31,905 Hz | 0,000 Hz | 22,857 Hz | 69,762 Hz | 59,048 Hz |
| 1 | sí | 26,667 Hz | 0,000 Hz | 9,524 Hz | 76,429 Hz | 6,905 Hz |
| 2 | no | 55,000 Hz | 253,571 Hz | 16,667 Hz | 55,476 Hz | 58,333 Hz |

En la semilla 2 el castigo aumenta la tasa en vez de reducirla. Brian2 también
emite avisos de orden abstracto y, en ejecuciones exploratorias con mayor tasa
PN, valores no finitos. Por ello C4 no puede declararse ganador aunque su
latencia cálida esté por debajo de 5 s.

## Límites

1. El benchmark usa un **maestro y errores simulados**, no un LLM real. Los
   tokens son costes fijos de diseño, no facturación de proveedor.
2. Gmail sigue siendo simulado. No se aplicaron etiquetas ni se accedió a una
   cuenta real.
3. Las muestras humanas de T01–T03 siguen pendientes.
4. El éxito es 1 en todas las condiciones porque el reintento seguro siempre
   funciona; por eso la decisión se apoya en errores repetidos, intentos,
   tokens y latencia.
5. La memoria se mide como tamaño del archivo SQLite, no como costo de modelo.
6. C4 es estocástico y su calibración no es reproducible en todas las semillas.

## Reproducción

```bash
make check
make bench
```

`make bench` ejecuta C0–C4 y regenera `results/f6_runs.csv`,
`results/f6_c4_calibration.csv`, `results/f6_summary.csv`,
`results/f6_decision.json` y `results/f6_summary.png`.

## Próximo paso recomendado

1. Usar C3 en la siguiente iteración de tareas y corrección de causas.
2. No usar C4 en producción hasta estabilizar su calibración entre semillas.
3. Mantener Gmail en simulación hasta presentar un plan de solo lectura y
   recibir aprobación explícita para cualquier escritura.
