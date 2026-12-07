# CR7 v7 · auditoría anatómica

**Misión:** CR7-V7-AUDIT-001  
**Estado:** auditoría real ejecutada; propuestas no verificadas; geometría sin modificar.  
**Fuente:** `static/verified/cr7_v6/cr7.blend`  
**SHA256 v6:** `91dfeca5ab24ab013be3f5c3cc0c96498053195ca9bc7cab7f95833d3cfd8be6`  
**Copia:** `CR7_v7.blend`, byte a byte independiente e inicialmente idéntica.  
**Referencia visual:** `static/references/cr7_reference.jpg`.

## 1. Inventario comprobado

- 248 objetos en escena: 130 mallas, 114 curvas, 2 cámaras y 2 luces.
- 24 materiales; una colección plana `Collection`.
- 123.415 vértices y 240.859 triángulos evaluados.
- **0 armatures**, 0 shape keys y 0 sistemas de partículos/pelo.
- Modificadores de subdivisión, bisel y normales ponderadas; sin simulaciones.
- El BLEND se abrió y renderizó sin errores en Blender headless.
- La diferencia entre 244 objetos del verificador y 248 del inventario se explica por cámaras y luces: el verificador cuenta solo mallas y curvas.

## 2. Vistas de diagnóstico

Se renderizaron frontal, posterior, izquierda, derecha, rostro y manos desde la copia v7. Ver `contact_sheet.jpg`, los seis PNG y `inventory.json`. La cámara se cambió únicamente para la auditoría; no se modificó la geometría ni los materiales.

## 3. Hallazgos

| ID | Clasificación | Región | Observación | Prioridad |
|---|---|---|---|---|
| A1 | Defecto comprobado | Espalda | La vista posterior muestra una camiseta lisa, sin dorsales, escápulas, pliegues ni costuras; el cuello queda desconectado visualmente del hombro. | Alta |
| A2 | Defecto comprobado | Rostro | Pómulos y mandíbula se leen como volúmenes esféricos superpuestos; el perfil tiene nariz y labios muy salientes y mentón poco integrado. | Alta |
| A3 | Defecto comprobado | Manos | Hay cinco dedos, pero se leen como dedos agrupados/rígidos; falta separación, flexión y anatomía de la palma. | Alta |
| A4 | Defecto comprobado | Topología/rig | No hay armature ni controles faciales; las piezas son objetos independientes, no una malla corporal continua. | Alta para digital human |
| A5 | Defecto comprobado | Piel | El material usa ruido procedural y SSS simple; no hay mapas de poros, arrugas, color ni variación capturados. | Media |
| A6 | Defecto probable | Uniforme | Falta evaluar el escudo, textos y costuras a alta resolución; el generador usa etiquetas planas y no UV fotográficas. | Media |
| A7 | No evaluable | Semejanza facial | La referencia frontal permite comparar silueta y rasgos generales, pero no demuestra identidad biométrica ni reconstruye perfiles no fotografiados. | Alta |
| A8 | No evaluable | Microdetalle | La referencia no permite validar poros, huellas, vello o subdivisiones microscópicas. | Media |

## 4. Elementos que deben conservarse

- Pose de brazos cruzados y silueta general de camiseta roja y pantalón verde.
- Proporiones medidas de v6: cabeza 0.153H, hombros 0.374H, cuello/cabeza 0.750, rodilla 0.286H y pie 0.159H.
- Presencia de cinco dedos por mano, 14 volúmenes musculares y 28 pares anatómicos simétricos.
- Cabello corto, colores de Portugal y renders frontales existentes.

## 5. Plan de corrección priorizado

1. **Organización:** duplicar y agrupar por regiones; nombrar objetos; crear colecciones; conservar la fuente intacta.
2. **Rostro:** sustituir volúmenes superpuestos por una cabeza escultórica continua o un sistema de regiones fusionadas; corregir perfil, cráneo, mandíbula y cuello antes de añadir microdetalle.
3. **Manos:** reconstruir por mano con palma, cinco dedos articulados, separación y uñas; mantener escala y pose.
4. **Espalda:** añadir dorsales, escápulas y costuras; revisar continuidad del cuello.
5. **Uniforme:** conservar paleta y pose; mejorar pliegues, costuras y legibilidad sin deformar textos.
6. **Rig:** añadir armature y controles faciales solo después de estabilizar topología.
7. **Piel:** incorporar mapas y shader multicapa después de la anatomía; no usar poros para ocultar defectos de volumen.

## 6. Pruebas de regresión

- SHA256 de v6 sin cambios.
- Apertura de v7 sin errores y renders repetibles.
- Cinco dedos por mano y límites de caja sin explosiones de escala.
- Proporciones dentro de los intervalos ya verificados.
- Comparación A/B desde la misma cámara.
- Ninguna propuesta se marca como verificada hasta tener render, geometría y evidencia ejecutada.

## 7. Limitaciones

La fuente es un modelo procedural estilizado, no un escaneo. La fotografía no muestra espalda, perfiles completos ni manos completas. Esta auditoría no certifica semejanza facial ni realismo. Los renders son de diagnóstico, no entregables finales de alta fidelidad.

## 8. Aprendizaje transferible

**No reconstruir lo que ya está bien construido. Diagnosticar, aislar el defecto, corregir y comprobar.** La secuencia válida es medir → preservar → diagnosticar → corregir una región → renderizar → verificar → recién entonces consolidar.
