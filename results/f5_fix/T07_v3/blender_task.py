
import bpy, json
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(size=2.0)
obj = bpy.context.object
bevel = obj.modifiers.new('Bevel', 'BEVEL')
bevel.width = 0.25
bevel.segments = 3
bpy.context.view_layer.objects.active = obj
bpy.ops.object.modifier_apply(modifier=bevel.name)
subdivision = obj.modifiers.new('Subdivision', 'SUBSURF')
subdivision.levels = 2
bpy.ops.object.modifier_apply(modifier=subdivision.name)
with open('results/f5_fix/T07_v3/modifiers.json', 'w', encoding='utf-8') as handle:
    json.dump({'vertices': len(obj.data.vertices), 'modifiers': [mod.name for mod in obj.modifiers], 'exception': False}, handle)
