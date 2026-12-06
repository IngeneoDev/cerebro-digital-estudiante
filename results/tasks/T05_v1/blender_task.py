
import bpy, json
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
color = (0.8, 0.1, 0.2)
prefix = 'Target'
material = bpy.data.materials.new('AssignedColor')
material.use_nodes = True
bsdf = material.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value = (*color, 1.0)
for index in range(3):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(index*2.0, 0.0, 0.5))
    obj = bpy.context.object
    obj.name = f'{prefix}_{index}'
    obj.data.materials.append(material)
rows = []
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        rows.append({
            'name': obj.name,
            'materials': [mat.name for mat in obj.data.materials],
            'colors': [list(mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value) for mat in obj.data.materials],
        })
with open('results/tasks/T05_v1/materials.json', 'w', encoding='utf-8') as handle:
    json.dump({'material_exists': 'AssignedColor' in bpy.data.materials, 'rows': rows, 'expected_color': list(color)}, handle)
