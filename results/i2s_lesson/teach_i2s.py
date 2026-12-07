import requests, hashlib, os

def sha(p):
    h = hashlib.sha256()
    d = open(p, 'rb').read()
    h.update(d)
    return h.hexdigest()

base = '/home/user/estudiante/results/i2s_lesson'
payload = {
    'backend': 'C3', 'task_id': 'T13', 'tool': 'blender.i2s', 'op': 'teach',
    'params': {'content': {'lesson': (
        'Metodo image-to-sculpt aprendido y verificado de punta a punta: la imagen se convierte en una '
        'escultura watertight medida contra ella. Claves: (1) una vista held-out que NUNCA participa en la '
        'reconstruccion y solo mide; (2) cribado de vistas por IoU<0.80 contra el hull de las demas; '
        '(3) pasadas registradas forms/surface/detail/polish con IoU por paso; (4) hoja de control por vista '
        '(IoU silueta, distancia de contorno, angulo de normal). Resultado real en 2GB: forms llega a IoU 0.920, '
        'detail/polish LO EMPEORAN a 0.779 y generan una nube de aletas; una apertura morfologica (smooth r=10/1000) '
        'quita 176 piezas sueltas y sube a 0.928. Leccion: mas pasadas no es mejor; detail/polish solo por regiones. '
        'Dos OOM corregidos: from_occupancy sembraba el campo con una gaussiana que vale 0.5 en todo el volumen, '
        'haciendo que band_idx devolviera la rejilla entera (~600MB) -> sembrar con EDT exacta; resample construia '
        'np.meshgrid de toda la rejilla -> trocear por rebanadas. Discrepancia detectada: final_mesh.npz lo escribe '
        'finish ANTES de smooth, asi que el turntable mostraba la malla con aletas mientras check decia 0.928; '
        'el numero y el render miraban objetos distintos. Regla confirmada: terminar sin errores no es correcto.'
    )}},
    'context_tags': ['image-to-sculpt', 'metodo', 'escultura', 'silhouette-iou', 'held-out-view',
                     'memory-oom', 'verification', 'blender'],
    'outcome': 'ok', 'verified': False,
    'agent': 'arena-agent', 'model': 'unspecified',
    'external_id': 'I2S-METHOD-001',
    'evidence': {
        'doc': 'results/i2s_lesson/METODO_ESCULTURA_DESDE_IMAGEN.md',
        'check_sheet': {'file': 'results/i2s_lesson/check_sheet.png', 'sha256': sha(base + '/check_sheet.png'),
                        'iou_mean': 0.928, 'outline_px': 3.067},
        'turntable': {'file': 'results/i2s_lesson/turntable_3views.png',
                      'sha256': sha(base + '/turntable_3views.png')},
        'sculpt_obj': {'file': 'results/i2s_lesson/sculpt.obj', 'sha256': sha(base + '/sculpt.obj'),
                       'vertices': 30737, 'faces': 61486},
        'patches': {'file': 'results/i2s_lesson/parches_o2c.patch', 'sha256': sha(base + '/parches_o2c.patch')},
        'progression_iou': {'hull': 0.81, 'forms': 0.920, 'surface': 0.871, 'detail': 0.803,
                            'polish': 0.779, 'after_smooth': 0.928},
        'pieces_dropped': 176,
        'config': {'res': 120, 'hull_res': 40, 'carve_vox': 0.025, 'input_long_side': 384},
        'not_verified': ['normales nan: sin FAL_KEY no hay mapas de normales; detail/polish usaron solo siluetas',
                         'ffmpeg ausente: sin timelapse mp4 ni hero.png'],
    },
}
r = requests.post('https://estudiante-cerebro-aprendiz.onrender.com/api/brain/teach', json=payload, timeout=120)
print(r.status_code, r.text[:300])
