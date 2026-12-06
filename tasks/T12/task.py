from __future__ import annotations

from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


PARAMS = {
    1: ((0.62, 0.015, 0.035, 1.0), (0.01, 0.28, 0.12, 1.0), (0.01, 0.24, 0.10, 1.0), "CR7 retrato Portugal"),
    2: ((0.88, 0.89, 0.86, 1.0), (0.01, 0.28, 0.12, 1.0), (0.48, 0.01, 0.025, 1.0), "CR7 Portugal visitante"),
    3: ((0.025, 0.045, 0.09, 1.0), (0.72, 0.48, 0.08, 1.0), (0.02, 0.03, 0.06, 1.0), "CR7 entrenamiento"),
}


class CR7CloneTask(BaseTask):
    task_id = "T12"
    family = "blender"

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

def material(name, color, metallic=0.0, roughness=0.5, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if emission:
        bsdf.inputs['Emission Color'].default_value = color
        bsdf.inputs['Emission Strength'].default_value = emission
    return mat

jersey = material('Camiseta', {jersey_color!r}, 0.05, 0.62)
trim = material('Detalle seleccion', {trim_color!r}, 0.1, 0.45)
shorts = material('Pantalon', {shorts_color!r}, 0.05, 0.65)
skin = material('Piel', (0.56, 0.34, 0.22, 1), 0.0, 0.58)
hair = material('Cabello', (0.025, 0.016, 0.012, 1), 0.0, 0.78)
boot = material('Botas', (0.55, 0.62, 0.06, 1), 0.45, 0.28)
white = material('Balon blanco', (0.92, 0.93, 0.90, 1), 0.0, 0.42)
black = material('Balon negro', (0.015, 0.018, 0.022, 1), 0.0, 0.5)
number_mat = material('Numero 7', (0.95, 0.72, 0.08, 1) if {self.variant} == 3 else (0.96, 0.96, 0.92, 1), 0.15, 0.35)
eye = material('Ojos', (0.035, 0.025, 0.02, 1), 0.0, 0.25)

def cube(name, loc, scale, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object; obj.name = name; obj.scale = scale; obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new('Bisel', 'BEVEL'); mod.width = bevel; mod.segments = 3
    return obj

def sphere(name, loc, scale, mat, segments=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=16, radius=1, location=loc)
    obj = bpy.context.object; obj.name = name; obj.scale = scale; obj.data.materials.append(mat); return obj

def cylinder_between(name, a, b, radius, mat, radius2=None):
    a = Vector(a); b = Vector(b); direction = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=radius, radius2=radius if radius2 is None else radius2, depth=direction.length, location=(a+b)/2)
    obj = bpy.context.object; obj.name = name; obj.rotation_euler = direction.to_track_quat('Z','Y').to_euler(); obj.data.materials.append(mat); return obj

# Exhibición, suelo y balón fuera del encuadre del retrato.
cube('Ground', (0,0,-0.13), (8,6,0.12), material('Suelo', (0.035,0.045,0.06,1),0.05,0.8))
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.35, depth=0.12, location=(0,0,-0.02))
podium = bpy.context.object; podium.name = 'Podio'; podium.data.materials.append(material('Podio', (0.055,0.065,0.08,1),0.35,0.4))
if {self.variant} != 1:
    ball_center = Vector((0.95,-0.42,0.32))
    sphere('Football', ball_center, (0.32,0.32,0.32), white, 32)
    for i, normal in enumerate(((0,-1,0.2),(-0.55,-0.75,0.25),(0.55,-0.75,0.2),(0,-0.65,0.9))):
        normal = Vector(normal).normalized()
        loc = ball_center + normal * 0.3
        bpy.ops.mesh.primitive_uv_sphere_add(segments=5, ring_count=3, radius=1, location=loc)
        patch = bpy.context.object; patch.name = f'BalonParche_{{i}}'; patch.scale = (0.085,0.085,0.016)
        patch.rotation_euler = normal.to_track_quat('Z','Y').to_euler(); patch.data.materials.append(black)

# Piernas más largas y proporcionadas, calcetas verdes y botas.
for side in (-1,1):
    x = side * 0.25
    cylinder_between(f'Muslo_{{side}}', (x,0,1.18), (x*1.06,0,0.72), 0.165, skin, 0.135)
    cylinder_between(f'Calceta_{{side}}', (x*1.06,0,0.75), (x*1.1,-0.01,0.27), 0.14, trim, 0.105)
    cylinder_between(f'AnilloCalceta_{{side}}', (x*1.06,0,0.72), (x*1.06,0,0.77), 0.145, jersey)
    cube(f'Bota_{{side}}', (x*1.12,-0.12,0.17), (0.25,0.44,0.17), white, 0.045)
    cube(f'Suela_{{side}}', (x*1.12,-0.12,0.09), (0.27,0.46,0.05), black, 0.012)

# Pantalón corto verde y torso de mayor longitud.
sphere('Cintura', (0,0,1.25), (0.4,0.24,0.22), shorts)
cube('PantalonCorto', (0,0,1.14), (0.74,0.44,0.36), shorts, 0.08)
for side in (-1,1):
    cube(f'FranjaPantalon_{{side}}', (side*0.365,-0.01,1.14), (0.035,0.45,0.3), jersey, 0.01)
bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.47, radius2=0.37, depth=0.94, location=(0,0,1.72))
torso = bpy.context.object; torso.name = 'Torso'; torso.data.materials.append(jersey)
cylinder_between('Cuerello', (0,0,2.16), (0,0,2.23), 0.17, black)
cylinder_between('CuerelloVerde', (0,0,2.19), (0,0,2.24), 0.175, trim)

# Brazos cruzados como en el retrato de referencia.
for side in (-1,1):
    cylinder_between(f'Manga_{{side}}', (side*0.38,0,2.06), (side*0.55,-0.02,1.76), 0.16, jersey, 0.13)
    cylinder_between(f'Puño_{{side}}', (side*0.55,-0.02,1.76), (side*0.55,-0.02,1.70), 0.135, black)
    cylinder_between(f'Antebrazo_{{side}}', (side*0.55,-0.03,1.70), (-side*0.27,-0.47,1.56 + side*0.035), 0.105, skin, 0.08)
    sphere(f'Mano_{{side}}', (-side*0.3,-0.49,1.57 + side*0.035), (0.12,0.075,0.09), skin)

# Cabeza más proporcionada y rasgos estilizados.
cylinder_between('Cuello', (0,0,2.19), (0,0,2.34), 0.12, skin)
sphere('Head', (0,-0.01,2.53), (0.245,0.215,0.285), skin, 40)
sphere('Hair', (0,0.025,2.72), (0.26,0.22,0.18), hair, 40)
cube('Flequillo', (0,-0.195,2.73), (0.37,0.07,0.09), hair, 0.035)
for side in (-1,1):
    sphere(f'Oreja_{{side}}', (side*0.245,-0.01,2.53), (0.048,0.04,0.075), skin)
    sphere(f'Ojo_{{side}}', (side*0.085,-0.208,2.55), (0.028,0.016,0.021), eye)
    cube(f'Ceja_{{side}}', (side*0.085,-0.213,2.595), (0.078,0.022,0.016), hair, 0.005)
sphere('Nariz', (0,-0.235,2.47), (0.04,0.052,0.062), skin)
cube('Sonrisa', (0,-0.22,2.39), (0.105,0.018,0.016), material('Sonrisa',(0.35,0.08,0.06,1)), 0.007)

# Dorsal, escudo estilizado y número 7.
bpy.ops.object.text_add(location=(0,-0.455,1.74), rotation=(1.57079632679,0,0))
text = bpy.context.object; text.name = 'JerseyNumber7'; text.data.body = '7'; text.data.align_x = 'CENTER'; text.data.align_y = 'CENTER'; text.data.size = 0.32; text.data.extrude = 0.01; text.data.materials.append(number_mat)
bpy.ops.object.convert(target='MESH')
bpy.ops.object.text_add(location=(0,-0.415,2.03), rotation=(1.57079632679,0,0))
label_obj = bpy.context.object; label_obj.name = 'JerseyLabel'; label_obj.data.body = 'PORTUGAL'; label_obj.data.align_x = 'CENTER'; label_obj.data.size = 0.062; label_obj.data.extrude = 0.005; label_obj.data.materials.append(number_mat)
bpy.ops.object.convert(target='MESH')
bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=0.075, depth=0.018, location=(0.21,-0.43,1.98), rotation=(1.57079632679,0,0))
crest = bpy.context.object; crest.name = 'PortugalCrest'; crest.scale = (1,1.15,1); crest.data.materials.append(trim)
bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=0.043, depth=0.022, location=(0.21,-0.445,1.98), rotation=(1.57079632679,0,0))
crest_inner = bpy.context.object; crest_inner.name = 'PortugalCrestInner'; crest_inner.data.materials.append(number_mat)

# Cámara y luz de estudio.
bpy.ops.object.camera_add(location=(3.0,-8.4,3.0))
camera = bpy.context.object; camera.name = 'Camera'; camera.rotation_euler = (Vector((0,0,1.46))-camera.location).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.camera = camera
bpy.ops.object.light_add(type='AREA', location=(3,-4,5)); bpy.context.object.name = 'KeyLight'; bpy.context.object.data.energy = 950
bpy.ops.object.light_add(type='AREA', location=(-4,-1,3)); bpy.context.object.name = 'FillLight'; bpy.context.object.data.energy = 550
bpy.ops.object.light_add(type='AREA', location=(1,4,4)); bpy.context.object.name = 'RimLight'; bpy.context.object.data.energy = 1200
scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.samples = 24; scene.cycles.use_denoising = False
scene.render.resolution_x = 640; scene.render.resolution_y = 720; scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'; scene.render.filepath = {str(output)!r}
bpy.ops.wm.save_as_mainfile(filepath={str(blend)!r})
bpy.ops.render.render(write_still=True)
rows = []
for obj in scene.objects:
    if obj.type == 'MESH':
        rows.append({{'name':obj.name,'materials':[m.name for m in obj.data.materials]}})
with open({str(metadata)!r},'w',encoding='utf-8') as handle:
    json.dump({{'label':{label!r},'variant':{self.variant},'object_count':len(rows),'rows':rows,'camera':scene.camera is not None,'lights':sum(o.type=='LIGHT' for o in scene.objects),'reference':'static/references/cr7_reference.jpg','reference_pose':'arms_crossed','identity_claim':False}},handle)
"""
        result = BlenderEnvironment(self.workspace).execute(script, output_json=metadata, timeout=180)
        result.update({"variant": self.variant, "output": str(output), "blend": str(blend)})
        return result
