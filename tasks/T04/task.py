from __future__ import annotations

from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


PARAMS = {1: (4, 2.5), 2: (5, 2.0), 3: (6, 1.8)}


class CubeGridTask(BaseTask):
    task_id = "T04"
    family = "blender"

    def run(self) -> dict[str, Any]:
        n, spacing = PARAMS[self.variant]
        output = self.workspace / "scene.json"
        script = f"""
import bpy, json
from mathutils import Vector
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
n = {n}
spacing = {spacing}
for i in range(n):
    for j in range(n):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(i*spacing, j*spacing, 0.5))
        bpy.context.object.name = f'Cube_{{i}}_{{j}}'
cubes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
bounds = []
for obj in cubes:
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    bounds.append({{
        'name': obj.name,
        'min': [min(v.x for v in corners), min(v.y for v in corners), min(v.z for v in corners)],
        'max': [max(v.x for v in corners), max(v.y for v in corners), max(v.z for v in corners)],
    }})
overlaps = 0
for i, a in enumerate(bounds):
    for b in bounds[i+1:]:
        if all(a['min'][axis] < b['max'][axis] and b['min'][axis] < a['max'][axis] for axis in range(3)):
            overlaps += 1
with open({str(output)!r}, 'w', encoding='utf-8') as handle:
    json.dump({{'object_count': len(cubes), 'bounds': bounds, 'overlaps': overlaps}}, handle)
"""
        result = BlenderEnvironment(self.workspace).execute(script, output_json=output)
        result.update({"n": n, "spacing": spacing, "output": str(output)})
        return result
