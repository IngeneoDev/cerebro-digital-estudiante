from __future__ import annotations

from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


PARAMS = {
    1: ((0.8, 0.1, 0.2), "Target"),
    2: ((0.1, 0.7, 0.3), "Paint"),
    3: ((0.2, 0.3, 0.9), "Color"),
}


class MaterialTask(BaseTask):
    task_id = "T05"
    family = "blender"

    def run(self) -> dict[str, Any]:
        color, prefix = PARAMS[self.variant]
        output = self.workspace / "materials.json"
        script = f"""
import bpy, json
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
color = {color!r}
prefix = {prefix!r}
material = bpy.data.materials.new('AssignedColor')
material.use_nodes = True
bsdf = material.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value = (*color, 1.0)
for index in range(3):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(index*2.0, 0.0, 0.5))
    obj = bpy.context.object
    obj.name = f'{{prefix}}_{{index}}'
    obj.data.materials.append(material)
rows = []
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        rows.append({{
            'name': obj.name,
            'materials': [mat.name for mat in obj.data.materials],
            'colors': [list(mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value) for mat in obj.data.materials],
        }})
with open({str(output)!r}, 'w', encoding='utf-8') as handle:
    json.dump({{'material_exists': 'AssignedColor' in bpy.data.materials, 'rows': rows, 'expected_color': list(color)}}, handle)
"""
        result = BlenderEnvironment(self.workspace).execute(script, output_json=output)
        result["output"] = str(output)
        return result
