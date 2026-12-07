# Comparación de inventarios v7 y v7.1

## Advertencia metodológica

Los números 123.415 vértices y 240.859 triángulos proceden de la auditoría de `CR7_v7.blend`, que es una copia binariamente idéntica a v6. Cuenta tanto objetos MESH como CURVE evaluados y convertidos a malla. Los números 98.107 vértices y 192.591 triángulos son de `CR7_v7_1.blend` y cuentan exclusivamente objetos MESH. Por tanto, comparar ambos como si se hubiera usado el mismo criterio es incorrecto.

## Comparación normalizada (MESH + CURVE evaluadas)

| Métrica | v7 (copia de v6) | v7.1 | Diferencia |
|---|---:|---:|---:|
| Objetos | 248 | 236 | -12 |
| Vértices evaluados | 123.415 | 120.577 | -2.838 |
| Triángulos evaluados | 240.859 | 235.151 | -5.708 |

Se retiraron 23 objetos (incluyendo la cabeza antigua y piezas faciales separadas) y se añadieron 11; otros objetos con el mismo nombre también cambiaron su geometría evaluada. No atribuimos todo el cambio exclusivamente a una causa. Las cifras proceden de Blender 4.3.2, depsgraph y `to_mesh()`.

## Lectura visual y límites

Las imágenes frontales y tres cuartos muestran un rostro estilizado con ojos prominentes, rasgos simplificados, cabello tipo casquete, líneas visibles junto a la mandíbula y una transición brusca hacia el cuello. La iluminación todavía es fuerte y las muestras son limitadas. No se ha verificado la semejanza con Cristiano Ronaldo, ni la calidad de las expresiones, ni el fotorrealismo.

La malla `HeadIntegrated` puede servir como base experimental y conservar sus controles para estudio, no como solución facial anatómica aprobada. La colección `Cabeza_v7_1` agrupa componentes faciales; no garantiza que cuello y cabello estén separados en colecciones completas. Antes de una v7.2 debe inventariarse y organizarse la separación sobre otra copia, sin modificar v7.1. No avanzar a manos antes de evaluar la cabeza.
