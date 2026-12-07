import bpy,json
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/user/estudiante/results/cr7_v7_1/CR7_v7_1.blend')
sc=bpy.context.scene; out={'objects':[],'lights':[],'world':None,'render':{},'camera':None}
for o in sc.objects:
    bb=[o.matrix_world@Vector(c) for c in o.bound_box] if o.type!='LIGHT' else []
    e={'n':o.name,'t':o.type,'col':[c.name for c in o.users_collection],'mat':[m.name for m in o.data.materials] if o.data and hasattr(o.data,'materials') else []}
    if bb: e['min']=[round(min(v[i] for v in bb),4) for i in range(3)]; e['max']=[round(max(v[i] for v in bb),4) for i in range(3)]
    out['objects'].append(e)
for l in sc.objects:
    if l.type=='LIGHT': out['lights'].append({'n':l.name,'type':l.data.type,'energy':l.data.energy,'color':list(l.data.color),'loc':[round(v,3) for v in l.location],'size':getattr(l.data,'size',None),'spot':getattr(l.data,'spot_size',None)})
w=sc.world; out['world']={'color':list(w.color),'nodes':[n.type for n in w.node_tree.nodes] if w.use_nodes else None}
if w.use_nodes:
    for n in w.node_tree.nodes:
        if n.type=='BACKGROUND': out['world']['bg']={'color':list(n.inputs['Color'].default_value),'strength':n.inputs['Strength'].default_value}
    if w.node_tree.nodes.get('Environment Texture'): out['world']['env']=w.node_tree.nodes['Environment Texture'].image.name if w.node_tree.nodes['Environment Texture'].image else None
out['render']={'engine':sc.render.engine,'res':[sc.render.resolution_x,sc.render.resolution_y],'samples':sc.cycles.samples,'denoise':sc.cycles.use_denoising,'view_transform':sc.view_settings.view_transform,'look':sc.view_settings.look,'exposure':sc.view_settings.exposure,'film_transparent':sc.render.film_transparent}
c=sc.camera; out['camera']={'n':c.name,'lens':c.data.lens,'loc':[round(v,3) for v in c.location],'type':c.data.type}
Path('/home/user/estudiante/results/cr7_v7_2/inventory.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
print('lights',json.dumps(out['lights']));print('render',out['render']);print('world',out['world']);print('camera',out['camera'])
for e in out['objects']:
    if 'min' in e and not any(x in e['n'] for x in ['CejaHebra','Mechon','Helix','Antihelix','Degradado','Esternocleido']): print(e['n'],e['t'],e['min'],e['max'],e['col'])
