# Método de escultura desde una imagen (aprendido de gokayfem/image-to-sculpt)

Registro de lo aprendido ejecutando el pipeline completo de punta a punta en este entorno
(2 GB de RAM, Blender 4.3.2, sin FAL_KEY). Fecha: 2026-12-07. Caso: `/tmp/fig_case` (figura sintética).

## 1. La idea central

Una imagen no se "esculpe" adivinando: se convierte en una **escultura watertight (sin agujeros) medida contra ella**.
Cada paso deja un registro numérico, y al final hay una hoja de control que compara la escultura con cada vista.

El ciclo es:

```
imagen → mapas frontales (máscara + profundidad métrica + normales)
       → vistas adicionales (generadas o importadas) registradas por búsqueda
       → cribado (una vista que no concuerda con las demás se rechaza)
       → hull visual (intersección de todos los conos de silueta)
       → pasadas de ajuste registradas (forms → surface → detail → polish)
       → cut / smooth (reparan aletas, telarañas y piezas sueltas)
       → check (hoja de control por vista)
       → finish (suavizado + OBJ/STL)
       → replay en Blender (.blend, turntable, GLB)
```

## 2. Por qué funciona: la vista reservada

El punto más importante del método: **una vista nunca participa en la reconstrucción**. Se aparta como
"held-out" y solo sirve para medir. Si el ajuste se hiciera contra todas las vistas, se sobreajustaría
y la hoja de control mentiría. Es el equivalente a un conjunto de validación en aprendizaje automático.

Las demás vistas se criban: si la silueta de una vista tiene IoU < 0,80 contra el hull formado por las otras,
se rechaza (es otro sujeto u otra pose, no otra cámara).

## 3. Las medidas que importan (hoja de control)

Por vista, tres números:

| medida | qué dice | valor sano |
|---|---|---|
| IoU de silueta | qué tanto se solapa la silueta de la escultura con la de la referencia | > 0,90 |
| distancia de contorno (px) | cuánto se desvía el borde, en píxeles | < 4 px |
| ángulo de normal (%, <15°) | qué proporción de la superficie mira hacia donde debe | > 70 % |

La regla que el usuario fijó —"una geometría no es correcta porque el script terminó sin errores"— se cumple
aquí de forma literal: la escultura **puede** terminar sin errores y aun así tener IoU 0,775. Hay que mirar la hoja.

## 4. Progresión real observada en este caso

| etapa | vértices | IoU media | observación |
|---|---|---|---|
| hull | 35.440 | ~0,81 | bloque cerrado, sin detalle |
| forms (10 pasadas) | — | 0,920 | la mejor cifra de todo el proceso |
| surface (14) | — | 0,871 | empieza a ceder |
| detail (14) | — | 0,803 | cede más |
| polish (4) | 112.604 | 0,779 | cede y **genera aletas** |
| finish | 115.925 | 0,789 | suaviza facetas, no las aletas |
| smooth (r=10/1000) | 30.737 | **0,928** | quita 176 piezas sueltas |

Lección clave: **más pasadas no es mejor**. Las pasadas de detalle movieron la superficie hacia las
siluetas de vistas que no aportaban información nueva y crearon una nube de aletas alrededor de la cintura.
El `smooth` (apertura morfológica) recuperó el resultado. En un caso real, `detail`/`polish` deberían
aplicarse solo en regiones con `parts` (ojos, boca, manos), no en todo el cuerpo.

## 5. Los dos fallos del entorno y su causa exacta

Los dos OOM no eran falta de memoria por el tamaño de la malla, sino **reservas desproporcionadas** en el código:

**a) `sdf.from_occupancy`**: sembraba el campo con una gaussiana (`0.5 - gaussian_filter`). Con `sigma=1`
el resultado vale ~0,5 **en todo el volumen**, no solo cerca de la superficie. Como el ancho de banda del
`reinit` es `6・vox`, `band_idx` devolvía **la rejilla entera** (167.076 puntos) y `mesh_closest` los multiplicaba
por 10 candidatos con matrices float64 → ~600 MB de pico. Con una esfera de prueba de 167k vóxeles se
reproducía el pico de 669 MB.
Corrección: sembrar con una EDT exacta (`distance_transform_edt`), que es una distancia real → la banda
queda fina (170 MB, −75 %).

**b) `sdf.resample`**: construía `np.stack(np.meshgrid(...))` de toda la rejilla a la vez. En una rejilla
grande son cientos de MB solo en índices (int64), más las copias float64 intermedias.
Corrección: procesar por rebanadas a lo largo del eje 0 (como ya hacía `mesh_closest` con su `chunk`).

**c) Procesos huérfanos**: dos `webapp.py` de sesiones anteriores retenían ~275 MB. En un entorno de 2 GB
esto es la diferencia entre terminar y morir. Conviene revisar `ps aux --sort=-rss` antes de reclamar OOM.

**d) `final_mesh.npz` desactualizado**: `finish` escribe `final_mesh.npz`, pero `smooth` se aplica después.
El replay de Blender lee `final_mesh.npz` y arrastra la malla vieja con la nube de aletas. Si se corre
`smooth` después de `finish`, hay que regenerar `final_mesh.npz` desde el último paso registrado.
Esto explica que el turntable mostrara la nube mientras `check` decía 0,928: **el número y el render
miraban objetos distintos**. Es exactamente el tipo de discrepancia que la regla del usuario debe atrapar.

## 6. Cómo se transfiere esto a CR7

El método es independiente del sujeto. Para una cabeza:

- **Entrada**: una foto frontal (más vistas laterales si existen). Sin profundidad métrica (no hay FAL_KEY),
  el pipeline cae a modo offline: `new` → `prep` (solo máscara) → `views --import` → `hull` → `fit`.
- **Lo que sí se hereda**: la disciplina de medición. Una cabeza esculpida a mano (como v7.2) puede
  pasar por el mismo control: renderizar la escultura desde la cámara de la foto, sacar la silueta,
  compararla con la del sujeto, y reportar IoU, distancia de contorno y error de normales.
- **Lo que no se hereda**: el hull visual exige varias vistas coherentes. Con una sola foto frontal,
  el hull es una extrusión de la silueta y la profundidad es una suposición — el propio programa lo avisa.
- **La regla de oro**: cada pasada registrada con número, y una vista que nunca se usa para esculpir.

## 7. Archivos de esta lección

- `check_sheet.png` — hoja de control final (5 vistas, IoU 0,93).
- `turntable_3views.png` — 3 vistas del turntable (0°, 45°, 90°).
- `final_step.png` — último paso del timelapse.
- `sculpt.obj` — escultura final (30.737 vértices).
- `parches_o2c.patch` — las dos correcciones de memoria al código del repo (sin commitear allí).

## 8. Reproducción exacta

```bash
# entorno (no persiste: recrear)
cd /home/user/uploads/image-to-sculpt
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# aplicar los parches de memoria
git apply /home/user/estudiante/results/i2s_lesson/parches_o2c.patch

# el caso ya existe en /tmp (no persiste): recrearlo con
#   synth -> recorte alpha -> new -> prep -> vistas propias -> views --import
# luego:
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py hull   /tmp/fig_case
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py fit    /tmp/fig_case --stage forms
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py fit    /tmp/fig_case --stage surface
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py fit    /tmp/fig_case --stage detail
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py fit    /tmp/fig_case --stage polish
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py smooth /tmp/fig_case
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py check  /tmp/fig_case
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py finish /tmp/fig_case
# regenerar final_mesh.npz desde el último paso (ver §5d) y luego:
.venv/bin/python skills/image-to-sculpt/scripts/i2s.py blender /tmp/fig_case
```

Notas de configuración usadas: `res=120`, `hull_res=40`, `carve_vox=1/40`, imagen de entrada 384 px de lado mayor.
Con `res=400` (por defecto) la rejilla de esculpido son 167 M vóxeles → 668 MB solo el campo.
