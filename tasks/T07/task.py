from __future__ import annotations

from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


PARAMS = {1: (0.15, 1, 1), 2: (0.20, 2, 2), 3: (0.25, 3, 2)}


class ModifierTask(BaseTask):
    task_id = "T07"
    family = "blender"

    def run(self) -> dict[str, Any]:
        width, segments, levels = PARAMS[self.variant]
        output = self.workspace / "modifiers.json"
        script = f"""
import bpy, json
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(size=2.0)
obj = bpy.context.object
bevel = obj.modifiers.new('Bevel', 'BEVEL')
bevel.width = {width}
bevel.segments = {segments}
bpy.context.view_layer.objects.active = obj
bpy.ops.object.modifier_apply(modifier=bevel.name)
subdivision = obj.modifiers.new('Subdivision', 'SUBSURF')
subdivision.levels = {levels}
bpy.ops.object.modifier_apply(modifier=subdivision.name)
with open({str(output)!r}, 'w', encoding='utf-8') as handle:
    json.dump({{'vertices': len(obj.data.vertices), 'modifiers': [mod.name for mod in obj.modifiers], 'exception': False}}, handle)
"""
        result = BlenderEnvironment(self.workspace).execute(script, output_json=output)
        result.update({"width": width, "segments": segments, "levels": levels, "output": str(output)})
        return result
