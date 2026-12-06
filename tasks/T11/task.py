from __future__ import annotations

from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


PARAMS = {
    1: ((0.55, 0.03, 0.04, 1.0), (0.55, 0.58, 0.62, 1.0), "Thor clasico"),
    2: ((0.03, 0.16, 0.55, 1.0), (0.75, 0.48, 0.08, 1.0), "Thor real"),
    3: ((0.02, 0.02, 0.03, 1.0), (0.05, 0.55, 0.95, 1.0), "Tormenta"),
}


class ThorCloneTask(BaseTask):
    task_id = "T11"
    family = "blender"

    def run(self) -> dict[str, Any]:
        cape, hammer, label = PARAMS[self.variant]
        output = self.workspace / "thor.png"
        metadata = self.workspace / "thor.json"
        blend = self.workspace / "thor.blend"
        script = f"""
import bpy, json
from mathutils import Vector

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def material(name, color, metallic=0.0, roughness=0.45, emission=0.0):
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

armor = material('Armadura azul', (0.035, 0.09, 0.18, 1), 0.75, 0.28)
armor_light = material('Armadura clara', (0.32, 0.38, 0.46, 1), 0.8, 0.25)
cape_mat = material('Capa', {cape!r}, 0.05, 0.7)
skin = material('Piel', (0.55, 0.32, 0.20, 1), 0.0, 0.65)
beard_mat = material('Barba', (0.16, 0.07, 0.025, 1), 0.0, 0.85)
leather = material('Cuero', (0.08, 0.035, 0.015, 1), 0.0, 0.75)
hammer_mat = material('Mjolnir', {hammer!r}, 0.85, 0.2, 0.15 if {self.variant} == 3 else 0.0)
eye_mat = material('Ojos', (0.1, 0.75, 1.0, 1), 0.2, 0.2, 2.0)

def cube(name, loc, scale, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object; obj.name = name; obj.scale = scale; obj.data.materials.append(mat); return obj

def sphere(name, loc, scale, mat, segments=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=16, radius=1, location=loc)
    obj = bpy.context.object; obj.name = name; obj.scale = scale; obj.data.materials.append(mat); return obj

def cylinder_between(name, a, b, radius, mat):
    a = Vector(a); b = Vector(b); direction = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=direction.length, location=(a+b)/2)
    obj = bpy.context.object; obj.name = name; obj.rotation_euler = direction.to_track_quat('Z','Y').to_euler(); obj.data.materials.append(mat); return obj

# Ground and silhouette.
cube('Ground', (0,0,-0.08), (4.5,3.2,0.12), material('Ground', (0.015,0.02,0.03,1),0.1,0.8))
# Legs and boots.
for side in (-1,1):
    cylinder_between(f'Leg_{{side}}', (side*0.27,0,0.25), (side*0.25,0,1.05), 0.16, armor)
    cube(f'Boot_{{side}}', (side*0.28,-0.08,0.18), (0.34,0.52,0.3), leather)
# Torso, belt and armor discs.
bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.62, radius2=0.43, depth=1.15, location=(0,0,1.55))
torso=bpy.context.object; torso.name='Torso'; torso.data.materials.append(armor)
cylinder_between('Belt', (0,0,1.02), (0,0,1.16), 0.56, leather)
for side in (-1,1):
    sphere(f'ArmorDisc_{{side}}', (side*0.25,-0.43,1.62), (0.18,0.05,0.18), armor_light)
# Arms.
cylinder_between('Arm_L', (-0.5,0,1.95), (-0.78,-0.02,1.25), 0.14, armor)
cylinder_between('Arm_R', (0.5,0,1.95), (0.82,-0.05,1.35), 0.14, armor)
sphere('Hand_L', (-0.8,-0.03,1.18), (0.15,0.14,0.16), skin)
sphere('Hand_R', (0.84,-0.06,1.28), (0.15,0.14,0.16), skin)
# Head, helmet, beard and eyes.
sphere('Head', (0,0,2.42), (0.31,0.28,0.35), skin)
sphere('HelmetDome', (0,0.02,2.56), (0.35,0.31,0.29), armor)
for side in (-1,1):
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=0.09, radius2=0.0, depth=0.48, location=(side*0.38,0.02,2.7))
    horn=bpy.context.object; horn.name=f'HelmetHorn_{{side}}'; horn.rotation_euler[1]=side*0.9; horn.data.materials.append(armor_light)
    sphere(f'Eye_{{side}}', (side*0.11,-0.265,2.45), (0.035,0.02,0.025), eye_mat)
sphere('Beard', (0,-0.12,2.2), (0.24,0.18,0.3), beard_mat)
# Cape as a curved mesh with thickness.
verts=[]; faces=[]
rows=10; cols=8
for i in range(rows):
    t=i/(rows-1)
    for j in range(cols):
        u=j/(cols-1)-0.5
        verts.append((u*(1.25+0.55*t), 0.34+0.22*t+0.08*(1-(2*u)**2), 2.12-1.9*t))
for i in range(rows-1):
    for j in range(cols-1):
        a=i*cols+j; faces.append((a,a+1,a+cols+1,a+cols))
mesh=bpy.data.meshes.new('CapeMesh'); mesh.from_pydata(verts,[],faces); mesh.update()
cape_obj=bpy.data.objects.new('Cape',mesh); bpy.context.collection.objects.link(cape_obj); cape_obj.data.materials.append(cape_mat)
solid=cape_obj.modifiers.new('Thickness','SOLIDIFY'); solid.thickness=0.035
# Mjolnir.
cylinder_between('HammerHandle', (0.9,-0.08,0.55), (0.9,-0.08,1.75), 0.055, leather)
cube('MjolnirHead', (0.9,-0.08,1.82), (0.55,0.38,0.34), hammer_mat)
# Camera and lights.
bpy.ops.object.camera_add(location=(4.6,-7.2,3.5))
camera=bpy.context.object; camera.name='Camera'; camera.rotation_euler=(Vector((0,0,1.35))-camera.location).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.camera=camera
bpy.ops.object.light_add(type='AREA', location=(3,-4,5)); bpy.context.object.name='KeyLight'; bpy.context.object.data.energy=900
bpy.ops.object.light_add(type='AREA', location=(-4,-1,3)); bpy.context.object.name='FillLight'; bpy.context.object.data.energy=500
bpy.ops.object.light_add(type='AREA', location=(1,4,4)); bpy.context.object.name='RimLight'; bpy.context.object.data.energy=1100
scene=bpy.context.scene
scene.render.engine='CYCLES'; scene.cycles.samples=16; scene.cycles.use_denoising=False
scene.render.resolution_x=640; scene.render.resolution_y=720; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'; scene.render.filepath={str(output)!r}
bpy.ops.wm.save_as_mainfile(filepath={str(blend)!r})
bpy.ops.render.render(write_still=True)
rows=[]
for obj in scene.objects:
    if obj.type=='MESH':
        rows.append({{'name':obj.name,'materials':[m.name for m in obj.data.materials]}})
with open({str(metadata)!r},'w',encoding='utf-8') as handle:
    json.dump({{'label':{label!r},'variant':{self.variant},'object_count':len(rows),'rows':rows,'camera':scene.camera is not None,'lights':sum(o.type=='LIGHT' for o in scene.objects)}},handle)
"""
        result = BlenderEnvironment(self.workspace).execute(script, output_json=metadata, timeout=180)
        result.update({"variant": self.variant, "output": str(output), "blend": str(blend)})
        return result
