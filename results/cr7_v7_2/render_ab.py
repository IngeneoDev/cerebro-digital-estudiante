import bpy,sys,json
from pathlib import Path
OUT=Path('/home/user/estudiante/results/cr7_v7_2/ab'); OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(OUT.parent)); import rig
tag=sys.argv[sys.argv.index('--')+1]
VIEWSET=sys.argv[sys.argv.index('--')+2].split(',') if len(sys.argv)>sys.argv.index('--')+2 else ['front','three_quarter','profile']
bpy.ops.wm.open_mainfile(filepath='/home/user/estudiante/results/cr7_v7_2/CR7_v7_2.blend' if tag=='v72' else '/home/user/estudiante/results/cr7_v7_1/CR7_v7_1.blend')
rig.rig(); rig.setup(700,875,48)
for v in VIEWSET:
    rig.shoot(v,OUT/f'{tag}_{v}.png')
