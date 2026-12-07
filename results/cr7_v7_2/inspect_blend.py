import bpy,json
from pathlib import Path
p='/home/user/estudiante/results/cr7_v7_1/CR7_v7_1.blend';bpy.ops.wm.open_mainfile(filepath=p)
rows=[]
for o in bpy.context.scene.objects:
 if any(s in o.name.lower() for s in ['head','cuello','cabeza','cabello','pelo','mechon','esterno','labio','surco','ojo','iris','pupila','parpado','ceja','oreja','helix','degradado']):
  rows.append({'name':o.name,'type':o.type,'loc':[round(x,4) for x in o.location],'dim':[round(x,4) for x in o.dimensions],'data':o.data.name if o.data else None,'collections':[c.name for c in o.users_collection]})
Path('/home/user/estudiante/results/cr7_v7_2/inspect.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));print(json.dumps(rows,ensure_ascii=False,indent=2))
