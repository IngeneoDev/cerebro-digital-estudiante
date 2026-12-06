# T11 y córtex digital hipotético

## Alcance

T11 construye un **Thor nórdico estilizado original** con geometría procedural en
Blender 4.3.2, materiales PBR, cámara, tres luces, capa con espesor y render PNG.
No utiliza capturas, fotografías ni activos de terceros. Las tres variantes
cambian capa y martillo. El verificador exige piezas, materiales, cámara, luces,
dimensiones y un PNG no vacío; no evalúa calidad artística.

El archivo `.blend` y el PNG se guardan en el espacio de trabajo de la consola y
se pueden descargar. La comprobación automática complementa —no sustituye— la
revisión visual humana.

## Córtex digital

`src/estudiante/cortical_hypothesis.py` define seis regiones virtuales. La
expansión dispersa y la asociación crecen con **lecciones verificadas**; la
memoria de trabajo crece con éxitos; la salida de valencia y la modulación
cambian con fallos. El sensorial crece con episodios. Estas reglas son una
heurística de visualización, no un modelo validado de neurogénesis.

`/cortex3d` presenta el crecimiento, sinapsis inducidas y eventos del docente.
Los fallos inyectados se identifican como tales. El modelo no afirma que el
cuerpo fungiforme de una mosca sea equivalente a la corteza humana, no implementa
tejido biológico y no modifica ningún sistema nervioso real.

## Evidencia y límites

La revisión de Parnas et al. (2024), *Learning & Memory*, describe codificación
dispersa y plasticidad KC→MBON en Drosophila y compara estos mecanismos con
memoria de mamíferos: https://pmc.ncbi.nlm.nih.gov/articles/PMC11199953/

La revisión de engramas de Josselyn & Tonegawa (2020), *Science*, describe
conjuntos neuronales dispersos, competencia, reactivación y neuromodulación:
https://www.nature.com/articles/s41380-023-02137-5

La comparación del desarrollo del palio y los cuerpos fungiformes sugiere
posibles homologías profundas, pero advierte diferencias morfológicas y de
conectividad: http://www.wiringthebrain.com/2010/09/ancient-origins-of-cerebral-cortex.html

Estas fuentes motivan una **analogía funcional**, no una equivalencia anatómica.
La visualización no demuestra aprendizaje biológico, conciencia ni capacidad de
un córtex humano real.

## Reproducción

```bash
.venv/bin/python -m pytest tests/test_t11_cortical.py -q
PYTHONPATH=src .venv/bin/python - <<'PY'
from estudiante.tasks import run_task
for variant in (1, 2, 3):
    result = run_task('T11', variant=variant, workspace='results/t11')
    print(variant, result.passed, result.elapsed_ms, result.checks)
PY
```
