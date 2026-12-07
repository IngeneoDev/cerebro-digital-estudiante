import bpy, bmesh, json, math, hashlib, shutil
from pathlib import Path
from mathutils import Vector

ROOT=Path('/home/user/estudiante'); OUT=ROOT/'results/cr7_v7_1'; OUT.mkdir(parents=True,exist_ok=True)
SRC=ROOT/'results/cr7_v7_audit/CR7_v7.blend'; BLEND=OUT/'CR7_v7_1.blend'
if not BLEND.exists(): shutil.copyfile(SRC,BLEND)
bpy.ops.wm.open_mainfile(filepath=str(BLEND))
scene=bpy.context.scene
old_prefixes=('Head','Menton','AnguloMandibular_','Pomulo_','Oreja_','Helix_','Antihelix_','LobuloOreja_','OjoBlanco_','Iris_','Pupila_','Brillo_','Parpado','PliegueOjo_','Ceja','Nariz','AlaNariz_','FosaNasal_','SurcoNasolabial_','Labio','Sonrisa','Philtrum','Columela')
removed=[]
for o in list(scene.objects):
    if o.name.startswith(old_prefixes):
        removed.append(o.name); bpy.data.objects.remove(o,do_unlink=True)

skin=bpy.data.materials['Piel']; skin_light=bpy.data.materials['Piel luz']; skin_shadow=bpy.data.materials['Piel sombra']
hair=bpy.data.materials['Cabello']; eye_white=bpy.data.materials['Ojo blanco']; iris=bpy.data.materials['Iris']; black=bpy.data.materials['Negro']; lip=bpy.data.materials['Labios']
# Piel más fina: poros y variación de color, sin ocultar la forma.
nodes=skin.node_tree.nodes; links=skin.node_tree.links; bsdf=nodes.get('Principled BSDF')
noise=nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=165; noise.inputs['Detail'].default_value=4
voronoi=nodes.new('ShaderNodeTexVoronoi'); voronoi.inputs['Scale'].default_value=210
bump=nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.08; bump.inputs['Distance'].default_value=.0015
links.new(voronoi.outputs['Distance'],bump.inputs['Height']); links.new(bump.outputs['Normal'],bsdf.inputs['Normal'])
ramp=nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(.48,.27,.18,1); ramp.color_ramp.elements[1].color=(.72,.47,.32,1)
links.new(noise.outputs['Fac'],ramp.inputs[0]); links.new(ramp.outputs[0],bsdf.inputs['Base Color'])

def gauss(x,z,cx,cz,sx,sz): return math.exp(-((x-cx)/sx)**2-((z-cz)/sz)**2)

def head_point(theta,phi):
    # theta alrededor del eje Z; y negativa = frente. phi de polo sur a norte.
    z=2.90+0.245*math.cos(phi)
    t=(z-2.655)/0.49
    jaw=1.0-0.24*math.exp(-((z-2.735)/.075)**2)
    cranium=1.0-.10*math.exp(-((z-3.075)/.07)**2)
    pole=max(0,math.sin(phi))**.42
    rx=.178*jaw*cranium*(.88+.12*math.sin(min(1,max(0,t))*math.pi))*pole
    ry=.157*(1.0-.12*math.exp(-((z-2.74)/.07)**2))*pole
    x=rx*math.cos(theta); front=max(0,-math.sin(theta))**5
    y=ry*math.sin(theta)
    # Proyección integrada de nariz, cejas, pómulos, labios y mentón.
    nose=.050*gauss(x,z,0,2.947,.028,.070)+.062*gauss(x,z,0,2.887,.033,.030)
    nose+=.020*(gauss(x,z,-.031,2.878,.016,.018)+gauss(x,z,.031,2.878,.016,.018))
    brow=.014*(gauss(x,z,-.072,2.998,.048,.020)+gauss(x,z,.072,2.998,.048,.020))
    socket=-.016*(gauss(x,z,-.073,2.962,.038,.026)+gauss(x,z,.073,2.962,.038,.026))
    cheek=.016*(gauss(x,z,-.118,2.857,.040,.045)+gauss(x,z,.118,2.857,.040,.045))
    muzzle=.012*gauss(x,z,0,2.820,.070,.040)
    lips=.016*gauss(x,z,0,2.803,.060,.012)+.012*gauss(x,z,0,2.784,.052,.013)
    chin=.027*gauss(x,z,0,2.735,.055,.036)
    y-=front*(nose+brow+socket+cheek+muzzle+lips+chin)
    # Ligera asimetría natural, no afecta la simetría macroscópica.
    y-=front*.0018*gauss(x,z,-.09,2.88,.05,.10)
    return (x,y,z)

segments=128; rings=96; verts=[]; faces=[]
for r in range(rings+1):
    phi=.015+(math.pi-.03)*r/rings
    for i in range(segments):
        theta=2*math.pi*i/segments; verts.append(head_point(theta,phi))
for r in range(rings):
    for i in range(segments):
        j=(i+1)%segments; a=r*segments+i; b=r*segments+j; c=(r+1)*segments+j; d=(r+1)*segments+i
        faces.append((a,b,c,d) if r<rings//2 else (a,d,c,b))
mesh=bpy.data.meshes.new('HeadIntegratedMesh'); mesh.from_pydata(verts,[],faces); mesh.update()
bm=bmesh.new(); bm.from_mesh(mesh); bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces)); bm.to_mesh(mesh); bm.free(); mesh.update()
head=bpy.data.objects.new('HeadIntegrated',mesh); bpy.context.collection.objects.link(head); head.data.materials.append(skin)
for p in mesh.polygons: p.use_smooth=True
# Topología cuadrangular con polos; expresiones mediante shape keys.
head.shape_key_add(name='Basis')
for name in ['Smile','Concentration','Tension','BrowRaise','EyesClosed']:
    key=head.shape_key_add(name=name)
    for i,v in enumerate(key.data):
        x,y,z=verts[i]
        if name=='Smile':
            corner=(gauss(x,z,-.058,2.798,.025,.020)+gauss(x,z,.058,2.798,.025,.020)); v.co.z+=.010*corner; v.co.y-=.003*corner
        elif name=='Concentration':
            amount=gauss(x,z,-.07,2.997,.05,.025)+gauss(x,z,.07,2.997,.05,.025); v.co.z-=.008*amount
        elif name=='Tension':
            amount=gauss(x,z,-.055,2.800,.03,.022)+gauss(x,z,.055,2.800,.03,.022); v.co.y-=.004*amount
        elif name=='BrowRaise':
            amount=gauss(x,z,-.07,3.005,.055,.03)+gauss(x,z,.07,3.005,.055,.03); v.co.z+=.012*amount
        elif name=='EyesClosed':
            amount=gauss(x,z,-.073,2.960,.038,.014)+gauss(x,z,.073,2.960,.038,.014); v.co.y+=.006*amount

def ellipsoid(name,loc,scale,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,location=loc); o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth=True
    return o

def tube(name,points,radius,mat):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; c.bevel_depth=radius; c.bevel_resolution=3; s=c.splines.new('BEZIER'); s.bezier_points.add(len(points)-1)
    for p,co in zip(s.bezier_points,points): p.co=co; p.handle_left_type='AUTO'; p.handle_right_type='AUTO'
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); o.data.materials.append(mat); return o

for side in (-1,1):
    ellipsoid(f'OjoBlanco_{side}',(side*.073,-.139,2.961),(.031,.024,.018),eye_white)
    ellipsoid(f'Iris_{side}',(side*.073,-.162,2.961),(.013,.005,.013),iris)
    ellipsoid(f'Pupila_{side}',(side*.073,-.167,2.961),(.0055,.0025,.006),black)
    tube(f'ParpadoSuperior_{side}',[(side*.041,-.145,2.961),(side*.072,-.163,2.979),(side*.105,-.145,2.961)],.0045,skin_shadow)
    tube(f'ParpadoInferior_{side}',[(side*.043,-.146,2.957),(side*.073,-.160,2.945),(side*.103,-.145,2.957)],.0032,skin_light)
    tube(f'Ceja_{side}',[(side*.032,-.145,3.002),(side*.073,-.158,3.014),(side*.120,-.140,3.000)],.0055,hair)
    for k in range(5): tube(f'CejaHebra_{side}_{k}',[(side*(.038+k*.016),-.150,3.004),(side*(.052+k*.016),-.158,3.012)],.0022,hair)
    # Oreja anatómica externa.
    ellipsoid(f'Oreja_{side}',(side*.180,-.005,2.894),(.030,.024,.056),skin)
    tube(f'Helix_{side}',[(side*.190,-.019,2.928),(side*.202,-.025,2.894),(side*.190,-.020,2.862)],.0055,skin_light)
    tube(f'Antihelix_{side}',[(side*.192,-.024,2.913),(side*.198,-.028,2.893),(side*.190,-.024,2.875)],.003,skin_shadow)
    tube(f'SurcoNasolabial_{side}',[(side*.043,-.151,2.841),(side*.055,-.148,2.817),(side*.054,-.141,2.797)],.0018,skin_shadow)
# Surco bucal integrado, sin labios esféricos.
tube('SurcoBucal',[(-.055,-.143,2.799),(-.025,-.156,2.796),(0,-.160,2.793),(.025,-.156,2.796),(.055,-.143,2.799)],.0022,skin_shadow)
tube('LabioInferior',[(-.047,-.147,2.786),(0,-.158,2.779),(.047,-.147,2.786)],.0032,lip)
# Cuello existente se conserva; añadir límites de esternocleidomastoideo.
# Cuello integrado existente; no añadir cordones superficiales.

scene.camera.data.type='PERSP'; scene.camera.data.lens=85
scene.cycles.samples=16; scene.cycles.use_denoising=False; scene.render.resolution_x=900; scene.render.resolution_y=900; scene.render.resolution_percentage=100
views=[('front',(0,-3.4,2.94),(0,-.02,2.92)),('profile_left',(-3.2,-.3,2.95),(0,0,2.91)),('profile_right',(3.2,-.3,2.95),(0,0,2.91)),('three_quarter',(2.1,-2.7,3.00),(0,-.02,2.91)),('eyes',(.35,-1.35,2.99),(0,-.08,2.96)),('nose_mouth',(.35,-1.30,2.88),(0,-.10,2.83))]
for name,loc,target in views:
    scene.camera.location=loc; scene.camera.rotation_euler=(Vector(target)-scene.camera.location).to_track_quat('-Z','Y').to_euler(); scene.render.filepath=str(OUT/f'{name}.png'); bpy.ops.render.render(write_still=True)
# Restaurar cámara de trabajo y guardar; no alterar v6 ni la auditoría v7.
scene.camera.location=(3.9,-7.4,2.85); scene.camera.rotation_euler=(Vector((0,0,1.62))-scene.camera.location).to_track_quat('-Z','Y').to_euler(); scene.camera.data.lens=68; scene.render.resolution_x=900; scene.render.resolution_y=1000; scene.render.filepath=str(OUT/'cr7.png')
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
metadata={'version':'7.1','source':str(SRC),'source_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),'blend_sha256':hashlib.sha256(BLEND.read_bytes()).hexdigest(),'removed_objects':removed,'head_vertices':len(verts),'head_faces':len(faces),'shape_keys':['Basis','Smile','Concentration','Tension','BrowRaise','EyesClosed'],'geometry_modified':True,'identity_verified':False,'photorealism_verified':False,'skin':'procedural_color_roughness_pores','views':[v[0] for v in views]}
(OUT/'metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)); print(json.dumps(metadata,ensure_ascii=False,indent=2))
