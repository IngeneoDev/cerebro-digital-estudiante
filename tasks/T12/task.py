from __future__ import annotations

from pathlib import Path
from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


PARAMS = {
    1: ((0.55, 0.004, 0.010, 1.0), (0.004, 0.075, 0.022, 1.0), (0.005, 0.090, 0.025, 1.0), "CR7 retrato Portugal"),
    2: ((0.86, 0.87, 0.84, 1.0), (0.004, 0.075, 0.022, 1.0), (0.42, 0.004, 0.008, 1.0), "CR7 Portugal visitante"),
    3: ((0.025, 0.04, 0.075, 1.0), (0.72, 0.46, 0.06, 1.0), (0.02, 0.025, 0.045, 1.0), "CR7 entrenamiento"),
    4: ((0.56, 0.006, 0.018, 1.0), (0.005, 0.24, 0.095, 1.0), (0.006, 0.20, 0.075, 1.0), "CR7 macroscópico Portugal"),
    5: ((0.56, 0.006, 0.018, 1.0), (0.005, 0.24, 0.095, 1.0), (0.006, 0.20, 0.075, 1.0), "CR7 anatómico Portugal"),
    6: ((0.56, 0.006, 0.018, 1.0), (0.005, 0.24, 0.095, 1.0), (0.006, 0.20, 0.075, 1.0), "CR7 refinado Portugal"),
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
        detail_output = self.workspace / "cr7_detail.png"
        hands_output = self.workspace / "cr7_hands.png"
        metadata = self.workspace / "cr7.json"
        blend = self.workspace / "cr7.blend"
        if self.variant in {4, 5, 6}:
            filename = {4: "cr7_detailed.py", 5: "cr7_anatomical.py", 6: "cr7_refined.py"}[self.variant]
            script = Path(__file__).with_name(filename).read_text(encoding="utf-8")
            replacements = {
                "__OUTPUT__": repr(str(output)),
                "__DETAIL_OUTPUT__": repr(str(detail_output)),
                "__HANDS_OUTPUT__": repr(str(hands_output)),
                "__BLEND__": repr(str(blend)),
                "__METADATA__": repr(str(metadata)),
                "__LABEL__": repr(label),
                "__VARIANT__": str(self.variant),
                "__EDITOR__": repr(getattr(__import__("builtins"), "_cr7_editor", "estudiante")),
            }
            for token, value in replacements.items():
                script = script.replace(token, value)
            result = BlenderEnvironment(self.workspace).execute(script, output_json=metadata, timeout=240)
            result.update({"variant": self.variant, "output": str(output), "detail_output": str(detail_output), "hands_output": str(hands_output), "blend": str(blend)})
            return result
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
skin = material('Piel', (0.64, 0.41, 0.29, 1), 0.0, 0.48, skin=True)
skin_shadow = material('Piel sombra', (0.46, 0.25, 0.17, 1), 0.0, 0.56, skin=True)
hair = material('Cabello', (0.028, 0.017, 0.011, 1), 0.0, 0.66)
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
cube('Ground', (0,0,-0.16), (10,8,0.12), material('Suelo', (0.48,0.50,0.53,1),0.0,0.82))
bpy.ops.mesh.primitive_cylinder_add(vertices=80, radius=1.22, depth=0.09, location=(0,0,-0.07))
podium = bpy.context.object; podium.name = 'Podio'; podium.data.materials.append(material('Podio', (0.30,0.32,0.35,1),0.15,0.48)); smooth(podium)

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
tube('CuelloV', [(-0.14,-0.165,2.15),(0,-0.225,2.015),(0.14,-0.165,2.15)], 0.014, trim)

# Brazos cruzados: un antebrazo delante del otro, manos apoyadas en el bícepe.
for side in (-1,1):
    shoulder = (side*0.43,0,2.04)
    sleeve_end = (side*0.53,-0.02,1.82)
    elbow = (side*0.52,-0.055,1.69 + side*0.025)
    wrist = (-side*0.255,-0.405,1.61 + side*0.055)
    capsule(f'Manga_{{side}}', shoulder, sleeve_end, 0.158, jersey, 0.128)
    cylinder_between(f'Puño_{{side}}', (side*0.53,-0.02,1.83), (side*0.525,-0.025,1.77), 0.132, black)
    cylinder_between(f'PuñoVerde_{{side}}', (side*0.53,-0.02,1.84), (side*0.528,-0.022,1.80), 0.135, trim)
    capsule(f'Brazo_{{side}}', sleeve_end, elbow, 0.112, skin, 0.101)
    capsule(f'Antebrazo_{{side}}', elbow, wrist, 0.096, skin, 0.071)
    hand = (-side*0.30,-0.425,1.64 + side*0.055)
    sphere(f'Mano_{{side}}', hand, (0.115,0.066,0.078), skin)
    for finger in range(4):
        x = -side*(0.245 + finger*0.030)
        z = 1.65 + side*0.055 - finger*0.008
        tube(f'Dedo_{{side}}_{{finger}}', [(x,-0.455,z),(x-side*0.035,-0.47,z-0.025)], 0.013, skin)
    tube(f'Pulgar_{{side}}', [(-side*0.34,-0.43,1.68 + side*0.055),(-side*0.29,-0.47,1.70 + side*0.055)], 0.016, skin)

# Cabeza adulta: cráneo, pómulos y mandíbula definidos, no una esfera infantil.
loft('Head', [
    (2.245,0.055,0.065,-0.005),(2.27,0.105,0.09,-0.005),
    (2.33,0.145,0.125,0.0),(2.42,0.175,0.150,0.0),
    (2.52,0.190,0.165,0.0),(2.60,0.195,0.170,0.005),
    (2.67,0.170,0.155,0.015),(2.72,0.100,0.100,0.020),
    (2.745,0.020,0.020,0.020)
], skin, segments=48, subdivision=2)
sphere('Menton', (0,-0.105,2.285), (0.090,0.070,0.055), skin)
for side in (-1,1):
    sphere(f'Oreja_{{side}}', (side*0.190,-0.005,2.50), (0.034,0.030,0.058), skin)
    sphere(f'OjoBlanco_{{side}}', (side*0.072,-0.153,2.525), (0.032,0.014,0.018), eye_white)
    sphere(f'Iris_{{side}}', (side*0.072,-0.166,2.525), (0.014,0.006,0.014), iris)
    sphere(f'Pupila_{{side}}', (side*0.072,-0.171,2.525), (0.006,0.003,0.008), black)
    sphere(f'Brillo_{{side}}', (side*0.068,-0.174,2.531), (0.003,0.002,0.003), white)
    tube(f'Parpado_{{side}}', [(side*0.038,-0.160,2.527),(side*0.072,-0.174,2.543),(side*0.108,-0.158,2.527)], 0.006, skin_shadow)
    tube(f'Ceja_{{side}}', [(side*0.032,-0.158,2.570),(side*0.075,-0.170,2.582),(side*0.122,-0.150,2.568)], 0.009, hair)
sphere('NarizPuente', (0,-0.158,2.500), (0.030,0.038,0.072), skin)
sphere('NarizPunta', (0,-0.198,2.455), (0.040,0.043,0.030), skin)
for side in (-1,1):
    sphere(f'FosaNasal_{{side}}', (side*0.026,-0.194,2.442), (0.010,0.008,0.006), skin_shadow)
# Boca discreta, ligeramente asimétrica.
tube('LabioSuperior', [(-0.058,-0.151,2.375),(-0.020,-0.170,2.382),(0,-0.174,2.378),(0.020,-0.170,2.382),(0.058,-0.151,2.375)], 0.007, lip)
tube('LabioInferior', [(-0.052,-0.154,2.365),(0,-0.171,2.357),(0.052,-0.154,2.365)], 0.007, lip)
tube('Sonrisa', [(-0.055,-0.160,2.372),(0,-0.176,2.365),(0.055,-0.160,2.372)], 0.003, skin_shadow)
# Corte de cabello corto, degradado lateral y mechones peinados hacia un lado.
loft('Hair', [
    (2.580,0.190,0.170,0.045),(2.630,0.200,0.175,0.040),
    (2.690,0.185,0.160,0.035),(2.740,0.120,0.105,0.030),
    (2.770,0.020,0.020,0.030)
], hair, segments=40, subdivision=2)
for side in (-1,1):
    sphere(f'Patilla_{{side}}', (side*0.182,-0.020,2.585), (0.026,0.040,0.078), hair)
    tube(f'Mechon_{{side}}', [(side*0.040,-0.130,2.725),(side*0.120,-0.125,2.710),(side*0.180,-0.070,2.665)], 0.014, hair)
    tube(f'Degradado_{{side}}', [(side*0.185,-0.030,2.640),(side*0.190,-0.020,2.600),(side*0.176,-0.015,2.560)], 0.010, hair)
for index, x in enumerate((-0.12,-0.08,-0.04,0.0,0.04,0.08,0.12)):
    tube(f'MechonFrontal_{{index}}', [(x,-0.125,2.700),(x+0.025,-0.145,2.665),(x+0.045,-0.135,2.625)], 0.010, hair)

# Escudo, número y detalles de camiseta.
shield('PortugalCrest', (0.215,-0.250,2.005), 0.82)
front_text('JerseyNumber7', '7', (0,-0.258,1.885), 0.27, number_mat)
front_text('JerseyLabel', 'PORTUGAL', (0,-0.238,2.055), 0.052, number_mat)
# Pliegues sutiles de tejido.
for side in (-1,1):
    tube(f'Pliegue_{{side}}', [(side*0.28,-0.20,1.48),(side*0.33,-0.22,1.60),(side*0.30,-0.21,1.70)], 0.006, jersey)

# Cámara de retrato cercano, alineada con el encuadre de busto de la foto.
bpy.ops.object.camera_add(location=(0.50,-3.90,2.48))
camera = bpy.context.object; camera.name = 'Camera'; camera.rotation_euler = (Vector((0,0,1.93))-camera.location).to_track_quat('-Z','Y').to_euler(); camera.data.lens = 72; bpy.context.scene.camera = camera
bpy.ops.object.light_add(type='AREA', location=(-3.0,-4.0,5.0)); bpy.context.object.name = 'KeyLight'; bpy.context.object.data.energy = 700; bpy.context.object.data.shape = 'DISK'; bpy.context.object.data.size = 4
bpy.ops.object.light_add(type='AREA', location=(3.5,-1.5,3.2)); bpy.context.object.name = 'FillLight'; bpy.context.object.data.energy = 350; bpy.context.object.data.size = 3
bpy.ops.object.light_add(type='AREA', location=(1.0,3.5,4.2)); bpy.context.object.name = 'RimLight'; bpy.context.object.data.energy = 800; bpy.context.object.data.size = 3
world = bpy.data.worlds.new('World') if not bpy.data.worlds else bpy.data.worlds[0]
world.use_nodes = True; world.node_tree.nodes['Background'].inputs[0].default_value = (0.65,0.67,0.70,1); world.node_tree.nodes['Background'].inputs[1].default_value = 0.55; bpy.context.scene.world = world
scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.samples = 16; scene.cycles.use_denoising = False
scene.view_settings.view_transform = 'Standard'; scene.view_settings.look = 'None'; scene.view_settings.exposure = -0.15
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
