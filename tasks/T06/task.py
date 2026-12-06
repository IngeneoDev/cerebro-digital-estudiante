from __future__ import annotations

from typing import Any

from envs.blender import BlenderEnvironment
from tasks.base import BaseTask


class RenderTask(BaseTask):
    task_id = "T06"
    family = "blender"

    def run(self) -> dict[str, Any]:
        output = self.workspace / "render.png"
        metadata = self.workspace / "render.json"
        script = f"""
import bpy, json
from mathutils import Vector
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
bpy.ops.object.camera_add(location=(5.0, -5.0, 4.0))
camera = bpy.context.object
camera.rotation_euler = (Vector((0.0, 0.0, 0.5)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
bpy.context.scene.camera = camera
bpy.ops.object.light_add(type='AREA', location=(3.0, -3.0, 5.0))
bpy.context.object.data.energy = 1000.0
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.resolution_x = 320
scene.render.resolution_y = 180
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = {str(output)!r}
bpy.ops.render.render(write_still=True)
with open({str(metadata)!r}, 'w', encoding='utf-8') as handle:
    json.dump({{'camera': scene.camera is not None, 'lights': sum(obj.type == 'LIGHT' for obj in scene.objects), 'resolution': [scene.render.resolution_x, scene.render.resolution_y]}}, handle)
"""
        BlenderEnvironment(self.workspace).execute(script, output_json=metadata)
        return {"output": str(output), "metadata": str(metadata)}
