import bpy,bmesh,json,hashlib
from pathlib import Path
OUT=Path('/home/user/estudiante/results/cr7_v7_1'); p=OUT/'CR7_v7_1.blend'
bpy.ops.wm.open_mainfile(filepath=str(p)); scene=bpy.context.scene
col=bpy.data.collections.get('Cabeza_v7_1') or bpy.data.collections.new('Cabeza_v7_1'); scene.collection.children.link(col) if col.name not in scene.collection.children else None
prefixes=('HeadIntegrated','OjoBlanco_','Iris_','Pupila_','Parpado','Ceja','Oreja_','Helix_','Antihelix_','Surco','Labio')
for o in list(scene.objects):
 if o.name.startswith(prefixes):
  for c in list(o.users_collection): c.objects.unlink(o)
  col.objects.link(o)
# Verificación de apertura, topología y shape keys.
head=bpy.data.objects['HeadIntegrated']; bm=bmesh.new(); bm.from_mesh(head.data); bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=0.000001); bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces)); boundary=[e for e in bm.edges if e.is_boundary]; bmesh.ops.holes_fill(bm,edges=boundary,sides=0); bm.to_mesh(head.data); bm.free(); bm=bmesh.new(); bm.from_mesh(head.data)
nonmanifold=sum(not e.is_manifold for e in bm.edges); volume=bm.calc_volume(); bm.free()
report={'blend':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'opens':True,'head_vertices':len(head.data.vertices),'head_polygons':len(head.data.polygons),'nonmanifold_edges':nonmanifold,'signed_volume':volume,'shape_keys':[k.name for k in head.data.shape_keys.key_blocks],'collection':col.name,'collection_objects':len(col.objects),'identity_verified':False,'photorealism_verified':False}
assert nonmanifold==0, report
assert report['shape_keys']==['Basis','Smile','Concentration','Tension','BrowRaise','EyesClosed']
bpy.ops.wm.save_as_mainfile(filepath=str(p)); report['sha256']=hashlib.sha256(p.read_bytes()).hexdigest(); (OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)); print(json.dumps(report,indent=2))
