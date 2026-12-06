from __future__ import annotations

from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


PARAMS = {
    1: ((0.62, 0.012, 0.025, 1.0), (0.01, 0.26, 0.11, 1.0), (0.01, 0.23, 0.095, 1.0), "CR7 retrato Portugal"),
    2: ((0.86, 0.87, 0.84, 1.0), (0.01, 0.26, 0.11, 1.0), (0.42, 0.01, 0.02, 1.0), "CR7 Portugal visitante"),
    3: ((0.025, 0.04, 0.075, 1.0), (0.72, 0.46, 0.06, 1.0), (0.02, 0.025, 0.045, 1.0), "CR7 entrenamiento"),
}


class CR7CloneTask(BaseTask):
    task_id = "T12"
    family = "blender"

    def teacher_run(self) -> dict[str, Any]:
        """Edición Blender del maestro: mismo algoritmo, entrega en MASTER/T12."""
        import builtins
        builtins._cr7_editor = "agente_maestro_blender"
        try:
            result = self.run()
        finally:
            del builtins._cr7_editor
        result["editor"] = "agente_maestro_blender"
        return result

    def run(self) -> dict[str, Any]:
        jersey_color, trim_color, shorts_color, label = PARAMS[self.variant]
        output = self.workspace / "cr7.png"
        metadata = self.workspace / "cr7.json"
        blend = self.workspace / "cr7.blend"
        script = f"""
import bpy, json
from mathutils import Vector

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def material(name, color, metallic=0.0, roughness=0.5, fabric=False, skin=False, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if skin:
        bsdf.inputs['Subsurface Weight'].default_value = 0.08
        bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.35, 0.18)
    if fabric:
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 170
        noise.inputs['Detail'].default_value = 2
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.16
        bump.inputs['Distance'].default_value = 0.018
        links.new(noise.outputs['Fac'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    if emission:
        bsdf.inputs['Emission Color'].default_value = color
        bsdf.inputs['Emission Strength'].default_value = emission
    return mat

jersey = material('Camiseta', {jersey_color!r}, 0.02, 0.66, fabric=True)
trim = material('Detalle seleccion', {trim_color!r}, 0.03, 0.52, fabric=True)
shorts = material('Pantalon', {shorts_color!r}, 0.02, 0.68, fabric=True)
skin = material('Piel', (0.58, 0.36, 0.24, 1), 0.0, 0.52, skin=True)
skin_shadow = material('Piel sombra', (0.43, 0.23, 0.15, 1), 0.0, 0.6, skin=True)
hair = material('Cabello', (0.018, 0.012, 0.009, 1), 0.0, 0.72)
black = material('Negro', (0.008, 0.01, 0.012, 1), 0.05, 0.42)
white = material('Blanco', (0.92, 0.93, 0.91, 1), 0.0, 0.38)
sock_white = material('Calceta blanca', (0.88, 0.89, 0.86, 1), 0.0, 0.62, fabric=True)
red = material('Rojo detalle', (0.52, 0.01, 0.02, 1), 0.0, 0.5)
gold = material('Dorado', (0.72, 0.49, 0.09, 1), 0.65, 0.25)
number_mat = material('Numero 7', (0.96, 0.96, 0.92, 1), 0.05, 0.38)
eye_white = material('Ojo blanco', (0.86, 0.86, 0.82, 1), 0.0, 0.22)
iris = material('Iris', (0.12, 0.065, 0.025, 1), 0.0, 0.2)
lip = material('Labios', (0.38, 0.12, 0.085, 1), 0.0, 0.48)
boot_mat = material('Botas', (0.55, 0.59, 0.61, 1), 0.25, 0.32)
sole_mat = material('Suela', (0.015, 0.018, 0.02, 1), 0.1, 0.48)

def smooth(obj):
    if obj.type == 'MESH':
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    return obj

def cube(name, loc, scale, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object; obj.name = name; obj.scale = scale; obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new('Bisel', 'BEVEL'); mod.width = bevel; mod.segments = 3
        obj.modifiers.new('Suave', 'WEIGHTED_NORMAL')
    return obj

def sphere(name, loc, scale, mat, segments=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=24, radius=1, location=loc)
    obj = bpy.context.object; obj.name = name; obj.scale = scale; obj.data.materials.append(mat)
    return smooth(obj)

def cylinder_between(name, a, b, radius, mat, radius2=None, vertices=32):
    a = Vector(a); b = Vector(b); direction = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=radius if radius2 is None else radius2, depth=direction.length, location=(a+b)/2)
    obj = bpy.context.object; obj.name = name; obj.rotation_euler = direction.to_track_quat('Z','Y').to_euler(); obj.data.materials.append(mat)
    return smooth(obj)

def capsule(name, a, b, radius, mat, radius2=None):
    cylinder_between(name, a, b, radius, mat, radius2)
    sphere(name + '_a', a, (radius, radius, radius), mat, 24)
    sphere(name + '_b', b, (radius2 or radius, radius2 or radius, radius2 or radius), mat, 24)

def loft(name, rings, mat, segments=40, subdivision=2):
    verts = []
    for z, rx, ry, cy in rings:
        for i in range(segments):
            angle = 2 * 3.14159265359 * i / segments
            verts.append((rx * __import__('math').cos(angle), cy + ry * __import__('math').sin(angle), z))
    faces = []
    for r in range(len(rings)-1):
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((r*segments+i, r*segments+j, (r+1)*segments+j, (r+1)*segments+i))
    faces.append(tuple(range(segments-1, -1, -1)))
    faces.append(tuple((len(rings)-1)*segments+i for i in range(segments)))
    mesh = bpy.data.meshes.new(name + 'Mesh'); mesh.from_pydata(verts, [], faces); mesh.update()
    obj = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(obj); obj.data.materials.append(mat); smooth(obj)
    if subdivision:
        mod = obj.modifiers.new('Subdivision', 'SUBSURF'); mod.levels = subdivision; mod.render_levels = subdivision
    return obj

def tube(name, points, radius, mat):
    curve = bpy.data.curves.new(name, 'CURVE'); curve.dimensions = '3D'; curve.resolution_u = 12; curve.bevel_depth = radius; curve.bevel_resolution = 3
    spline = curve.splines.new('BEZIER'); spline.bezier_points.add(len(points)-1)
    for point, co in zip(spline.bezier_points, points):
        point.co = co; point.handle_left_type = 'AUTO'; point.handle_right_type = 'AUTO'
    obj = bpy.data.objects.new(name, curve); bpy.context.collection.objects.link(obj); obj.data.materials.append(mat)
    return obj

def front_text(name, body, loc, size, mat, extrude=0.006):
    bpy.ops.object.text_add(location=loc, rotation=(1.57079632679,0,0))
    obj = bpy.context.object; obj.name = name; obj.data.body = body; obj.data.align_x = 'CENTER'; obj.data.align_y = 'CENTER'; obj.data.size = size; obj.data.extrude = extrude; obj.data.materials.append(mat)
    bpy.ops.object.convert(target='MESH')
    return obj

def shield(name, loc, scale=1.0):
    outline = [(-0.085,0.10),(0.085,0.10),(0.075,-0.02),(0,-0.11),(-0.075,-0.02)]
    verts = [(x*scale, 0, y*scale) for x,y in outline]
    mesh = bpy.data.meshes.new(name + 'Mesh'); mesh.from_pydata(verts, [], [tuple(range(5))]); mesh.update()
    obj = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(obj); obj.location = loc; obj.rotation_euler = (1.57079632679,0,0); obj.data.materials.append(white)
    solid = obj.modifiers.new('Grosor', 'SOLIDIFY'); solid.thickness = 0.012
    inner = bpy.data.objects.new(name + 'Inner', mesh.copy()); bpy.context.collection.objects.link(inner); inner.location = (loc[0],loc[1]-0.008,loc[2]); inner.rotation_euler = obj.rotation_euler; inner.scale = (0.78,0.78,0.78); inner.data.materials.clear(); inner.data.materials.append(red)
    for i, x in enumerate((-0.035,0,0.035)):
        cube(name + f'Punto_{{i}}', (loc[0]+x*scale,loc[1]-0.018,loc[2]+0.02*scale), (0.014*scale,0.008,0.014*scale), gold, 0.003)
    cube(name + 'Cruz', (loc[0],loc[1]-0.019,loc[2]-0.015*scale), (0.018*scale,0.008,0.055*scale), trim, 0.002)

# Estudio y podio.
cube('Ground', (0,0,-0.16), (10,8,0.12), material('Suelo', (0.12,0.13,0.145,1),0.0,0.82))
bpy.ops.mesh.primitive_cylinder_add(vertices=80, radius=1.22, depth=0.09, location=(0,0,-0.07))
podium = bpy.context.object; podium.name = 'Podio'; podium.data.materials.append(material('Podio', (0.075,0.085,0.10,1),0.25,0.42)); smooth(podium)

# Piernas, calcetas blancas con banda roja y botas.
for side in (-1,1):
    hip = (side*0.22,0,1.28)
    knee = (side*0.25,-0.025,0.76)
    ankle = (side*0.27,-0.035,0.24)
    capsule(f'Muslo_{{side}}', hip, knee, 0.155, skin, 0.12)
    sphere(f'Rodilla_{{side}}', knee, (0.125,0.12,0.13), skin)
    capsule(f'Calceta_{{side}}', knee, ankle, 0.118, sock_white, 0.085)
    cylinder_between(f'BandaCalceta_{{side}}', (side*0.25,-0.025,0.75), (side*0.25,-0.025,0.81), 0.123, red)
    cube(f'Bota_{{side}}', (side*0.28,-0.15,0.15), (0.24,0.43,0.16), boot_mat, 0.055)
    cube(f'Suela_{{side}}', (side*0.28,-0.15,0.075), (0.26,0.45,0.05), sole_mat, 0.015)
    for sx in (-0.07,0.07):
        for sy in (-0.12,0.12):
            cylinder_between(f'Estudiante_{{side}}_{{sx}}_{{sy}}', (side*0.28+sx,-0.15+sy,0.05), (side*0.28+sx,-0.15+sy,0.015), 0.018, sole_mat, vertices=12)

# Pantalón corto con laterales rojos.
loft('Cintura', [(1.18,0.34,0.21,0),(1.34,0.37,0.23,0),(1.43,0.35,0.22,0)], shorts)
for side in (-1,1):
    capsule(f'PantalonCorto_{{side}}', (side*0.2,0,1.34), (side*0.23,-0.005,1.05), 0.19, shorts, 0.175)
    tube(f'FranjaPantalon_{{side}}', [(side*0.37,-0.01,1.36),(side*0.4,-0.01,1.18),(side*0.37,-0.01,1.04)], 0.018, red)
front_text('ShortsNumber7', '7', (0.235,-0.195,1.13), 0.12, white)

# Torso atlético con silueta de camiseta.
loft('Torso', [(1.36,0.34,0.21,0),(1.52,0.37,0.23,0),(1.78,0.43,0.25,0),(2.02,0.48,0.24,0),(2.13,0.39,0.21,0),(2.17,0.22,0.16,0)], jersey, subdivision=2)
cylinder_between('Cuello', (0,0,2.12), (0,0,2.31), 0.115, skin, 0.12)
# Cuello y puños con detalles verde y negro.
tube('Cuerello', [(-0.17,-0.02,2.15),(-0.12,-0.15,2.17),(0,-0.18,2.18),(0.12,-0.15,2.17),(0.17,-0.02,2.15)], 0.025, black)
tube('CuerelloVerde', [(-0.15,-0.025,2.16),(-0.1,-0.16,2.18),(0,-0.185,2.19),(0.1,-0.16,2.18),(0.15,-0.025,2.16)], 0.012, trim)

# Brazos cruzados, con músculo y manos.
for side in (-1,1):
    shoulder = (side*0.43,0,2.04)
    sleeve_end = (side*0.55,-0.015,1.79)
    elbow = (side*0.56,-0.04,1.72)
    wrist = (-side*0.27,-0.43,1.56 + side*0.035)
    capsule(f'Manga_{{side}}', shoulder, sleeve_end, 0.155, jersey, 0.125)
    cylinder_between(f'Puño_{{side}}', (side*0.55,-0.015,1.80), (side*0.56,-0.02,1.74), 0.13, black)
    cylinder_between(f'PuñoVerde_{{side}}', (side*0.55,-0.015,1.81), (side*0.555,-0.017,1.78), 0.133, trim)
    capsule(f'Brazo_{{side}}', sleeve_end, elbow, 0.112, skin, 0.10)
    capsule(f'Antebrazo_{{side}}', elbow, wrist, 0.098, skin, 0.072)
    sphere(f'Mano_{{side}}', (-side*0.3,-0.445,1.57 + side*0.035), (0.12,0.07,0.085), skin)
    for finger in range(4):
        x = -side*(0.22 + finger*0.035)
        tube(f'Dedo_{{side}}_{{finger}}', [(x,-0.475,1.58 + side*0.035),(x-side*0.02,-0.49,1.55 + side*0.035)], 0.014, skin)

# Cabeza con mandíbula definida y rasgos finos.
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=1, location=(0,-0.005,2.52))
head = bpy.context.object; head.name = 'Head'; head.data.materials.append(skin)
for vertex in head.data.vertices:
    z = vertex.co.z
    if z < -0.05:
        factor = 0.74 + 0.26 * max(0.0, 1.0 + z)
        vertex.co.x *= factor
        vertex.co.y *= 0.92
head.scale = (0.235,0.205,0.275); smooth(head)
sphere('Menton', (0,-0.09,2.31), (0.12,0.105,0.075), skin)
sphere('NarizPuente', (0,-0.215,2.49), (0.038,0.045,0.085), skin)
sphere('NarizPunta', (0,-0.25,2.44), (0.05,0.055,0.04), skin)
for side in (-1,1):
    sphere(f'Oreja_{{side}}', (side*0.235,-0.005,2.5), (0.042,0.035,0.07), skin)
    sphere(f'OjoBlanco_{{side}}', (side*0.082,-0.196,2.535), (0.043,0.019,0.024), eye_white)
    sphere(f'Iris_{{side}}', (side*0.082,-0.214,2.535), (0.018,0.008,0.019), iris)
    sphere(f'Pupila_{{side}}', (side*0.082,-0.221,2.535), (0.008,0.004,0.010), black)
    tube(f'Parpado_{{side}}', [(side*0.04,-0.208,2.54),(side*0.082,-0.222,2.558),(side*0.125,-0.205,2.54)], 0.008, skin_shadow)
    tube(f'Ceja_{{side}}', [(side*0.035,-0.205,2.585),(side*0.085,-0.215,2.60),(side*0.135,-0.195,2.585)], 0.012, hair)
# Boca y sonrisa.
tube('LabioSuperior', [(-0.07,-0.203,2.385),(0,-0.225,2.395),(0.07,-0.203,2.385)], 0.010, lip)
tube('LabioInferior', [(-0.06,-0.205,2.375),(0,-0.22,2.365),(0.06,-0.205,2.375)], 0.009, lip)
tube('Sonrisa', [(-0.065,-0.213,2.38),(0,-0.226,2.372),(0.065,-0.213,2.38)], 0.004, skin_shadow)
# Cabello con corte corto y entradas.
sphere('Hair', (0,0.025,2.70), (0.245,0.215,0.145), hair)
cube('Flequillo', (0,-0.175,2.73), (0.36,0.075,0.085), hair, 0.035)
for side in (-1,1):
    sphere(f'Patilla_{{side}}', (side*0.215,-0.015,2.61), (0.035,0.06,0.11), hair)
    tube(f'Mechon_{{side}}', [(side*0.05,-0.19,2.76),(side*0.14,-0.16,2.74),(side*0.21,-0.08,2.70)], 0.018, hair)

# Escudo, número y detalles de camiseta.
shield('PortugalCrest', (0.205,-0.255,1.98), 0.9)
front_text('JerseyNumber7', '7', (0,-0.265,1.73), 0.31, number_mat)
front_text('JerseyLabel', 'PORTUGAL', (0,-0.245,2.03), 0.058, number_mat)
# Pliegues sutiles de tejido.
for side in (-1,1):
    tube(f'Pliegue_{{side}}', [(side*0.28,-0.20,1.48),(side*0.33,-0.22,1.60),(side*0.30,-0.21,1.70)], 0.006, jersey)

# Cámara de retrato y luces de estudio.
bpy.ops.object.camera_add(location=(2.2,-8.6,2.75))
camera = bpy.context.object; camera.name = 'Camera'; camera.rotation_euler = (Vector((0,0,1.43))-camera.location).to_track_quat('-Z','Y').to_euler(); camera.data.lens = 70; bpy.context.scene.camera = camera
bpy.ops.object.light_add(type='AREA', location=(-3.5,-4.5,5.5)); bpy.context.object.name = 'KeyLight'; bpy.context.object.data.energy = 850; bpy.context.object.data.shape = 'DISK'; bpy.context.object.data.size = 4
bpy.ops.object.light_add(type='AREA', location=(4,-2,3.5)); bpy.context.object.name = 'FillLight'; bpy.context.object.data.energy = 450; bpy.context.object.data.size = 3
bpy.ops.object.light_add(type='AREA', location=(1,4,4.5)); bpy.context.object.name = 'RimLight'; bpy.context.object.data.energy = 1000; bpy.context.object.data.size = 3
world = bpy.data.worlds.new('World') if not bpy.data.worlds else bpy.data.worlds[0]
world.use_nodes = True; world.node_tree.nodes['Background'].inputs[0].default_value = (0.18,0.19,0.21,1); world.node_tree.nodes['Background'].inputs[1].default_value = 0.45; bpy.context.scene.world = world
scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.samples = 32; scene.cycles.use_denoising = False
scene.render.resolution_x = 640; scene.render.resolution_y = 720; scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'; scene.render.filepath = {str(output)!r}
bpy.ops.wm.save_as_mainfile(filepath={str(blend)!r})
bpy.ops.render.render(write_still=True)
rows = []
for obj in scene.objects:
    if obj.type == 'MESH':
        rows.append({{'name':obj.name,'materials':[m.name for m in obj.data.materials]}})
with open({str(metadata)!r},'w',encoding='utf-8') as handle:
    json.dump({{'label':{label!r},'variant':{self.variant},'object_count':len(rows),'rows':rows,'camera':scene.camera is not None,'lights':sum(o.type=='LIGHT' for o in scene.objects),'reference':'static/references/cr7_reference.jpg','reference_pose':'arms_crossed','identity_claim':False,'editor':{getattr(__import__('builtins'), '_cr7_editor', 'estudiante')!r}}},handle)
"""
        result = BlenderEnvironment(self.workspace).execute(script, output_json=metadata, timeout=180)
        result.update({"variant": self.variant, "output": str(output), "blend": str(blend)})
        return result
