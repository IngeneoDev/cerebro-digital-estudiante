import json, sys
import requests

u = 'https://estudiante-cerebro-aprendiz.onrender.com'
payload = {
    'task_id': 'T12',
    'tool': 'blender.cr7',
    'op': 'teach',
    'params': {
        'content': {
            'lesson': ('En CR7 v7.2, la malla facial unica con rasgos labrados corrige proporcion, '
                       'cuello y orbita frente a v7.1, pero el cabello tipo casco y la nariz sin '
                       'transicion nasolabial no superan la prueba de mejora visible. No avanzar a manos.'),
            'evidence': {
                'ab_image': 'results/cr7_v7_2/ab/AB_v71_vs_v72.png',
                'blend_sha256': '1e4746fa775678db1351d2b5106cdd290b42af9d8c27a5cd92b382a2f5ed595c',
                'v71_sha256': '57d6ed7e3746be59c7a17638fd51307ecc032c019a86e9065b30fca1c8c979c4',
                'structural': {
                    'vertices': 58466, 'faces': 58688, 'boundary_edges': 0,
                    'non_manifold': 0, 'width_over_height': 0.673, 'eye_z_over_head': 0.495,
                },
                'visual_verdict': 'parcial: mejor en proporcion/cuello/ojos, peor en cabello',
                'defects_fixed': [
                    'signo del eje frontal',
                    'bump duplicado en material Piel',
                    'iris sin geometria por recorte',
                    'parpado tapando el ojo',
                ],
                'verified': False,
            },
        }
    },
    'context_tags': ['CR7', 'facial', 'anatomy', 'ab-comparison', 'blender', 'v7.2'],
    'agent': 'arena-agent',
    'model': 'unspecified',
    'external_id': 'CR7-V7.2-ANATOMY-ITER1-001',
    'outcome': 'partial',
}
r = requests.post(u + '/api/brain/teach', json=payload, timeout=90)
print('status', r.status_code)
try:
    d = r.json()
    print(json.dumps({k: d.get(k) for k in ('episode_id', 'contribution_id', 'duplicate', 'verified', 'message')}, ensure_ascii=False))
except Exception:
    print(r.text[:400])
