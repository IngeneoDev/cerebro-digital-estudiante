import bpy
import json
import math
from mathutils import Vector

OUTPUT = __OUTPUT__
DETAIL_OUTPUT = __DETAIL_OUTPUT__
HANDS_OUTPUT = __HANDS_OUTPUT__
BLEND = __BLEND__
METADATA = __METADATA__
LABEL = __LABEL__
VARIANT = __VARIANT__
EDITOR = __EDITOR__

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for block in list(datablocks):
        if block.users == 0:
            datablocks.remove(block)


def material(name, color, metallic=0.0, roughness=0.5, fabric=False, skin=False, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if skin:
        bsdf.inputs["Subsurface Weight"].default_value = 0.12
        bsdf.inputs["Subsurface Radius"].default_value = (0.9, 0.38, 0.20)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 95
        noise.inputs["Detail"].default_value = 3
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.10
        bump.inputs["Distance"].default_value = 0.012
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if fabric:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 220
        noise.inputs["Detail"].default_value = 2
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.20
        bump.inputs["Distance"].default_value = 0.014
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


jersey = material("Camiseta", (0.56, 0.006, 0.018, 1), 0.01, 0.70, fabric=True)
jersey_dark = material("Camiseta sombra", (0.34, 0.004, 0.010, 1), 0.01, 0.74, fabric=True)
trim = material("Detalle seleccion", (0.005, 0.24, 0.095, 1), 0.02, 0.55, fabric=True)
shorts = material("Pantalon", (0.006, 0.20, 0.075, 1), 0.01, 0.72, fabric=True)
skin = material("Piel", (0.62, 0.39, 0.27, 1), 0.0, 0.46, skin=True)
skin_shadow = material("Piel sombra", (0.40, 0.21, 0.14, 1), 0.0, 0.55, skin=True)
skin_light = material("Piel luz", (0.72, 0.48, 0.33, 1), 0.0, 0.44, skin=True)
hair = material("Cabello", (0.018, 0.011, 0.007, 1), 0.0, 0.58)
hair_light = material("Cabello luz", (0.045, 0.026, 0.014, 1), 0.0, 0.52)
black = material("Negro", (0.006, 0.008, 0.010, 1), 0.05, 0.40)
white = material("Blanco", (0.92, 0.93, 0.90, 1), 0.0, 0.34)
sock_white = material("Calceta blanca", (0.86, 0.88, 0.85, 1), 0.0, 0.64, fabric=True)
red = material("Rojo detalle", (0.50, 0.008, 0.016, 1), 0.0, 0.48)
gold = material("Dorado", (0.76, 0.50, 0.075, 1), 0.72, 0.22)
number_mat = material("Numero 7", (0.97, 0.97, 0.92, 1), 0.02, 0.36)
eye_white = material("Ojo blanco", (0.84, 0.85, 0.81, 1), 0.0, 0.18)
iris = material("Iris", (0.11, 0.075, 0.030, 1), 0.0, 0.16)
lip = material("Labios", (0.36, 0.10, 0.070, 1), 0.0, 0.42)
nail = material("Unas", (0.76, 0.55, 0.45, 1), 0.0, 0.30)
boot_mat = material("Botas", (0.62, 0.66, 0.69, 1), 0.35, 0.28)
boot_accent = material("Bota acento", (0.80, 0.55, 0.12, 1), 0.55, 0.24)
sole_mat = material("Suela", (0.012, 0.016, 0.020, 1), 0.12, 0.42)
ground_mat = material("Suelo", (0.030, 0.045, 0.065, 1), 0.05, 0.76)
podium_mat = material("Podio", (0.075, 0.105, 0.140, 1), 0.30, 0.38)


def smooth(obj):
    if obj.type == "MESH":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    return obj


def cube(name, loc, scale, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Bisel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new("Suave", "WEIGHTED_NORMAL")
    return obj


def ellipsoid(name, loc, scale, mat, segments=40, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    return smooth(obj)


def cylinder_between(name, a, b, radius, mat, radius2=None, vertices=32):
    a = Vector(a)
    b = Vector(b)
    direction = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=radius if radius2 is None else radius2, depth=direction.length, location=(a + b) / 2)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(mat)
    return smooth(obj)


def capsule(name, a, b, radius, mat, radius2=None):
    cylinder_between(name, a, b, radius, mat, radius2)
    ellipsoid(name + "_a", a, (radius, radius, radius), mat, 24, 16)
    ellipsoid(name + "_b", b, (radius2 or radius, radius2 or radius, radius2 or radius), mat, 24, 16)


def profile_limb(name, start, end, profiles, mat, segments=40, subdivision=2):
    """Tubo orgánico con perfiles musculares a lo largo de un eje."""
    start = Vector(start)
    end = Vector(end)
    axis = (end - start).normalized()
    helper = Vector((0, 1, 0)) if abs(axis.z) < 0.90 else Vector((1, 0, 0))
    u = axis.cross(helper).normalized()
    v = axis.cross(u).normalized()
    verts = []
    for t, rx, ry in profiles:
        center = start.lerp(end, t)
        for index in range(segments):
            angle = 2 * math.pi * index / segments
            verts.append(tuple(center + u * (rx * math.cos(angle)) + v * (ry * math.sin(angle))))
    faces = []
    for ring in range(len(profiles) - 1):
        for index in range(segments):
            following = (index + 1) % segments
            faces.append((ring * segments + index, ring * segments + following, (ring + 1) * segments + following, (ring + 1) * segments + index))
    faces.append(tuple(range(segments - 1, -1, -1)))
    faces.append(tuple((len(profiles) - 1) * segments + index for index in range(segments)))
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    smooth(obj)
    if subdivision:
        mod = obj.modifiers.new("Subdivision", "SUBSURF")
        mod.levels = subdivision
        mod.render_levels = subdivision
    return obj


def muscle(name, loc, scale, mat, rotation=(0, 0, 0)):
    obj = ellipsoid(name, loc, scale, mat, 32, 20)
    obj.rotation_euler = rotation
    return obj


def muscle_between(name, start, end, width, depth, mat):
    start = Vector(start)
    end = Vector(end)
    direction = end - start
    obj = ellipsoid(name, (start + end) / 2, (width, depth, direction.length * 0.58), mat, 32, 20)
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    return obj


def loft(name, rings, mat, segments=48, subdivision=1, front_boost=0.0):
    verts = []
    for z, rx, ry, cy in rings:
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            y = cy + ry * math.sin(angle)
            if math.sin(angle) < 0:
                y -= front_boost * max(0.0, -math.sin(angle))
            verts.append((rx * math.cos(angle), y, z))
    faces = []
    for r in range(len(rings) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((r * segments + i, r * segments + j, (r + 1) * segments + j, (r + 1) * segments + i))
    faces.append(tuple(range(segments - 1, -1, -1)))
    faces.append(tuple((len(rings) - 1) * segments + i for i in range(segments)))
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    smooth(obj)
    if subdivision:
        mod = obj.modifiers.new("Subdivision", "SUBSURF")
        mod.levels = subdivision
        mod.render_levels = subdivision
    return obj


def tube(name, points, radius, mat, resolution=10):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = resolution
    curve.bevel_depth = radius
    curve.bevel_resolution = 3
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, co in zip(spline.bezier_points, points):
        point.co = co
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def front_text(name, body, loc, size, mat, extrude=0.004):
    bpy.ops.object.text_add(location=loc, rotation=(math.pi / 2, 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.data.body = body
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.data.size = size
    obj.data.extrude = extrude
    obj.data.materials.append(mat)
    bpy.ops.object.convert(target="MESH")
    return obj


def shield(name, loc, scale=1.0):
    outline = [(-0.085, 0.10), (0.085, 0.10), (0.075, -0.02), (0, -0.11), (-0.075, -0.02)]
    verts = [(x * scale, 0, y * scale) for x, y in outline]
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], [tuple(range(5))])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (math.pi / 2, 0, 0)
    obj.data.materials.append(white)
    solid = obj.modifiers.new("Grosor", "SOLIDIFY")
    solid.thickness = 0.010
    inner = bpy.data.objects.new(name + "Inner", mesh.copy())
    bpy.context.collection.objects.link(inner)
    inner.location = (loc[0], loc[1] - 0.007, loc[2])
    inner.rotation_euler = obj.rotation_euler
    inner.scale = (0.78, 0.78, 0.78)
    inner.data.materials.clear()
    inner.data.materials.append(red)
    for i, x in enumerate((-0.035, 0, 0.035)):
        cube(name + f"Punto_{i}", (loc[0] + x * scale, loc[1] - 0.015, loc[2] + 0.02 * scale), (0.013 * scale, 0.007, 0.013 * scale), gold, 0.002)
    cube(name + "Cruz", (loc[0], loc[1] - 0.016, loc[2] - 0.015 * scale), (0.017 * scale, 0.007, 0.052 * scale), trim, 0.002)


# Estudio y podio.
cube("Ground", (0, 0, -0.13), (12, 10, 0.14), ground_mat, 0.02)
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.18, depth=0.10, location=(0, 0, -0.045))
podium = bpy.context.object
podium.name = "Podio"
podium.data.materials.append(podium_mat)
smooth(podium)

# Piernas adultas con perfiles musculares, rodilla, tendones y botas detalladas.
for side in (-1, 1):
    hip = (side * 0.22, 0, 1.55)
    knee = (side * 0.27, -0.025, 0.94)
    ankle = (side * 0.29, -0.035, 0.27)
    profile_limb(f"Muslo_{side}", hip, knee, [
        (0.00, 0.158, 0.168), (0.18, 0.176, 0.184), (0.46, 0.170, 0.178),
        (0.74, 0.140, 0.148), (0.92, 0.120, 0.126), (1.00, 0.112, 0.118),
    ], skin)
    ellipsoid(f"Rodilla_{side}", knee, (0.122, 0.116, 0.128), skin)
    muscle(f"Musculo_Cuadriceps_{side}", (side * 0.255, -0.118, 1.20), (0.072, 0.040, 0.220), skin, (0.08, side * 0.04, 0))
    tube(f"TendonRotuliano_{side}", [(side * 0.27, -0.132, 1.02), (side * 0.275, -0.140, 0.91), (side * 0.282, -0.120, 0.82)], 0.008, skin_light)
    profile_limb(f"Pantorrilla_{side}", knee, ankle, [
        (0.00, 0.108, 0.112), (0.16, 0.128, 0.132), (0.34, 0.122, 0.128),
        (0.58, 0.098, 0.104), (0.82, 0.078, 0.084), (1.00, 0.074, 0.078),
    ], skin)
    muscle(f"Musculo_Gemelo_{side}", (side * 0.285, 0.052, 0.73), (0.080, 0.055, 0.155), skin, (-0.10, 0, side * 0.02))
    tube(f"TendonAquiles_{side}", [(side * 0.29, 0.055, 0.52), (side * 0.29, 0.048, 0.34), (side * 0.29, 0.020, 0.24)], 0.010, skin_light)
    profile_limb(f"Calceta_{side}", (side * 0.285, -0.030, 0.84), ankle, [
        (0.00, 0.108, 0.110), (0.30, 0.102, 0.104), (0.72, 0.086, 0.090), (1.00, 0.079, 0.082),
    ], sock_white)
    cylinder_between(f"BandaCalceta_{side}", (side * 0.283, -0.030, 0.80), (side * 0.282, -0.030, 0.86), 0.112, red)
    cylinder_between(f"BandaCalcetaVerde_{side}", (side * 0.283, -0.030, 0.86), (side * 0.281, -0.030, 0.90), 0.110, trim)
    # Botas con volumen, suela, tacón, cordones y studs.
    ellipsoid(f"Bota_{side}", (side * 0.30, -0.13, 0.16), (0.125, 0.215, 0.105), boot_mat)
    ellipsoid(f"PunteraBota_{side}", (side * 0.30, -0.285, 0.135), (0.128, 0.115, 0.075), boot_mat)
    ellipsoid(f"TalonBota_{side}", (side * 0.30, 0.035, 0.175), (0.112, 0.095, 0.105), boot_mat)
    cube(f"Suela_{side}", (side * 0.30, -0.16, 0.070), (0.27, 0.50, 0.055), sole_mat, 0.018)
    cube(f"Tacon_{side}", (side * 0.30, 0.035, 0.085), (0.22, 0.16, 0.08), sole_mat, 0.012)
    tube(f"BandaBota_{side}", [(side * 0.30 - 0.10, -0.12, 0.20), (side * 0.30, -0.18, 0.255), (side * 0.30 + 0.10, -0.12, 0.20)], 0.012, boot_accent)
    for lace in range(6):
        y = -0.05 - lace * 0.037
        z = 0.255 - lace * 0.006
        tube(f"LenguaBota_{side}_{lace}", [(side * 0.30 - 0.055, y, z), (side * 0.30 + 0.055, y - 0.012, z + 0.004)], 0.006, white)
    for sx in (-0.085, 0.085):
        for sy in (-0.17, 0.02, 0.17):
            cylinder_between(f"Estudiante_{side}_{sx}_{sy}", (side * 0.30 + sx, -0.16 + sy, 0.045), (side * 0.30 + sx, -0.16 + sy, 0.012), 0.017, sole_mat, vertices=10)

# Pantalón corto con cintura, perneras y costuras.
loft("Cintura", [(1.50, 0.33, 0.20, 0), (1.66, 0.35, 0.22, 0), (1.76, 0.32, 0.20, 0)], shorts)
for side in (-1, 1):
    capsule(f"PantalonCorto_{side}", (side * 0.19, 0, 1.64), (side * 0.235, -0.005, 1.30), 0.195, shorts, 0.180)
    tube(f"FranjaPantalon_{side}", [(side * 0.36, -0.005, 1.67), (side * 0.405, -0.010, 1.49), (side * 0.38, -0.010, 1.29)], 0.017, red)
    tube(f"CosturaPantalon_{side}", [(side * 0.10, -0.190, 1.62), (side * 0.20, -0.200, 1.42), (side * 0.24, -0.180, 1.30)], 0.004, jersey_dark)
front_text("ShortsNumber7", "7", (0.235, -0.198, 1.43), 0.115, white)

# Torso atlético y silueta de camiseta.
loft("Torso", [
    (1.70, 0.31, 0.20, -0.005), (1.86, 0.34, 0.22, -0.008),
    (2.08, 0.40, 0.245, -0.010), (2.30, 0.46, 0.255, -0.010),
    (2.44, 0.415, 0.225, -0.005), (2.51, 0.31, 0.180, 0),
    (2.55, 0.20, 0.135, 0),
], jersey, segments=56, subdivision=2, front_boost=0.012)
profile_limb("Cuello", (0, 0, 2.48), (0, 0, 2.72), [(0.0, 0.150, 0.140), (0.45, 0.145, 0.135), (1.0, 0.135, 0.130)], skin)
for side in (-1, 1):
    muscle_between(f"Trapecio_{side}", (side * 0.07, 0.035, 2.68), (side * 0.31, 0.015, 2.50), 0.065, 0.045, skin)
tube("Cuerello", [(-0.18, -0.015, 2.50), (-0.13, -0.15, 2.52), (0, -0.19, 2.53), (0.13, -0.15, 2.52), (0.18, -0.015, 2.50)], 0.026, black)
tube("CuerelloVerde", [(-0.155, -0.020, 2.51), (-0.11, -0.16, 2.53), (0, -0.198, 2.54), (0.11, -0.16, 2.53), (0.155, -0.020, 2.51)], 0.012, trim)
tube("CuelloV", [(-0.14, -0.17, 2.49), (0, -0.235, 2.34), (0.14, -0.17, 2.49)], 0.013, trim)
for side in (-1, 1):
    tube(f"CosturaLateral_{side}", [(side * 0.31, -0.03, 1.74), (side * 0.37, -0.04, 2.06), (side * 0.405, -0.03, 2.36)], 0.007, jersey_dark)
    tube(f"PliegueTorso_{side}", [(side * 0.27, -0.215, 1.82), (side * 0.33, -0.235, 1.98), (side * 0.30, -0.225, 2.13)], 0.006, jersey_dark)
    tube(f"PlieguePecho_{side}", [(side * 0.08, -0.250, 2.26), (side * 0.22, -0.255, 2.23), (side * 0.34, -0.230, 2.18)], 0.005, jersey_dark)

# Brazos cruzados simétricos con músculos, tendones y manos de cinco dedos.
for side in (-1, 1):
    shoulder = (side * 0.38, 0, 2.38)
    sleeve_end = (side * 0.48, -0.025, 2.14)
    elbow = (side * 0.48, -0.070, 2.02)
    wrist = (-side * 0.360, -0.365, 2.10)
    profile_limb(f"Manga_{side}", shoulder, sleeve_end, [
        (0.00, 0.158, 0.160), (0.22, 0.170, 0.168), (0.62, 0.148, 0.150), (1.00, 0.129, 0.132),
    ], jersey)
    cylinder_between(f"Puño_{side}", (side * 0.48, -0.022, 2.15), (side * 0.475, -0.028, 2.09), 0.134, black)
    cylinder_between(f"PuñoVerde_{side}", (side * 0.48, -0.020, 2.16), (side * 0.478, -0.025, 2.12), 0.137, trim)
    profile_limb(f"Brazo_{side}", sleeve_end, elbow, [
        (0.00, 0.108, 0.112), (0.28, 0.118, 0.122), (0.58, 0.108, 0.114), (0.84, 0.094, 0.100), (1.00, 0.090, 0.096),
    ], skin)
    muscle_between(f"Musculo_Biceps_{side}", (side * 0.465, -0.115, 2.20), (side * 0.475, -0.130, 2.08), 0.056, 0.044, skin)
    muscle_between(f"Musculo_Triceps_{side}", (side * 0.465, 0.045, 2.20), (side * 0.475, 0.030, 2.08), 0.052, 0.042, skin)
    tube(f"TendonCodo_{side}", [(side * 0.48, -0.150, 2.05), (side * 0.47, -0.165, 2.01), (side * 0.44, -0.180, 1.99)], 0.007, skin_light)
    profile_limb(f"Antebrazo_{side}", elbow, wrist, [
        (0.00, 0.094, 0.098), (0.20, 0.104, 0.106), (0.44, 0.092, 0.094), (0.72, 0.076, 0.080), (1.00, 0.064, 0.068),
    ], skin)
    muscle_between(f"Musculo_Flexor_{side}", (side * 0.44, -0.150, 2.01), (-side * 0.28, -0.355, 2.095), 0.040, 0.032, skin)
    tube(f"TendonMuneca_{side}", [(-side * 0.28, -0.345, 2.13), (-side * 0.33, -0.380, 2.14), (-side * 0.36, -0.390, 2.12)], 0.006, skin_light)
    hand = (-side * 0.415, -0.390, 2.10)
    ellipsoid(f"Mano_{side}", hand, (0.085, 0.052, 0.068), skin)
    muscle(f"Musculo_Thenar_{side}", (hand[0] + side * 0.015, -0.425, hand[2] + 0.040), (0.034, 0.018, 0.030), skin)
    muscle(f"Musculo_Hipotenar_{side}", (hand[0] + side * 0.025, -0.423, hand[2] - 0.036), (0.028, 0.016, 0.026), skin)
    direction = side
    for finger in range(4):
        base = (hand[0] + direction * 0.060, -0.478, hand[2] + (finger - 1.5) * 0.027)
        first = (base[0] + direction * 0.036, base[1] - 0.006, base[2] - 0.004)
        second = (first[0] + direction * 0.030, first[1] + 0.010, first[2] - 0.012)
        tip = (second[0] + direction * 0.022, second[1] + 0.017, second[2] - 0.019)
        tube(f"Dedo_{side}_{finger}_0", [base, first], 0.0115, skin)
        tube(f"Dedo_{side}_{finger}_1", [first, second], 0.0105, skin)
        tube(f"Dedo_{side}_{finger}_2", [second, tip], 0.0090, skin)
        ellipsoid(f"Nudillo_{side}_{finger}", base, (0.014, 0.013, 0.014), skin, 16, 10)
        ellipsoid(f"Una_{side}_{finger}", (tip[0], tip[1] - 0.006, tip[2] + 0.004), (0.011, 0.004, 0.015), nail, 16, 10)
    thumb_base = (hand[0] - direction * 0.020, -0.445, hand[2] + 0.058)
    thumb_mid = (thumb_base[0] + direction * 0.035, -0.470, thumb_base[2] + 0.018)
    thumb_tip = (thumb_mid[0] + direction * 0.030, -0.492, thumb_mid[2] - 0.030)
    tube(f"Pulgar_{side}_0", [thumb_base, thumb_mid], 0.014, skin)
    tube(f"Pulgar_{side}_1", [thumb_mid, thumb_tip], 0.012, skin)
    ellipsoid(f"UnaPulgar_{side}", (thumb_tip[0], thumb_tip[1] - 0.006, thumb_tip[2] + 0.003), (0.012, 0.004, 0.016), nail, 16, 10)

# Cabeza adulta con cráneo, mandíbula y pómulos definidos.
loft("Head", [
    (2.66, 0.055, 0.065, -0.005), (2.70, 0.105, 0.095, -0.005),
    (2.76, 0.145, 0.125, 0.000), (2.84, 0.170, 0.145, 0.000),
    (2.92, 0.182, 0.155, 0.002), (3.00, 0.180, 0.158, 0.004),
    (3.07, 0.160, 0.140, 0.008), (3.12, 0.095, 0.085, 0.010),
    (3.14, 0.015, 0.015, 0.010),
], skin, segments=64, subdivision=2, front_boost=0.008)
ellipsoid("Menton", (0, -0.100, 2.705), (0.072, 0.048, 0.038), skin)
for side in (-1, 1):
    ellipsoid(f"AnguloMandibular_{side}", (side * 0.112, -0.062, 2.748), (0.026, 0.030, 0.036), skin)
    ellipsoid(f"Pomulo_{side}", (side * 0.116, -0.128, 2.862), (0.028, 0.010, 0.020), skin)
    ellipsoid(f"Oreja_{side}", (side * 0.188, -0.002, 2.89), (0.034, 0.030, 0.058), skin)
    tube(f"Helix_{side}", [(side * 0.196, -0.020, 2.92), (side * 0.208, -0.026, 2.89), (side * 0.196, -0.023, 2.86)], 0.007, skin_shadow)
    tube(f"Antihelix_{side}", [(side * 0.198, -0.024, 2.905), (side * 0.204, -0.028, 2.885), (side * 0.196, -0.025, 2.870)], 0.004, skin_light)
    ellipsoid(f"LobuloOreja_{side}", (side * 0.190, -0.010, 2.848), (0.020, 0.020, 0.024), skin)
    ellipsoid(f"OjoBlanco_{side}", (side * 0.074, -0.150, 2.965), (0.030, 0.013, 0.017), eye_white)
    ellipsoid(f"Iris_{side}", (side * 0.074, -0.164, 2.965), (0.014, 0.006, 0.014), iris)
    ellipsoid(f"Pupila_{side}", (side * 0.074, -0.169, 2.965), (0.006, 0.003, 0.008), black)
    ellipsoid(f"Brillo_{side}", (side * 0.070, -0.172, 2.971), (0.003, 0.002, 0.003), white, 16, 10)
    tube(f"ParpadoSuperior_{side}", [(side * 0.040, -0.157, 2.968), (side * 0.074, -0.173, 2.984), (side * 0.108, -0.155, 2.968)], 0.006, skin_shadow)
    tube(f"ParpadoInferior_{side}", [(side * 0.042, -0.157, 2.960), (side * 0.074, -0.170, 2.950), (side * 0.106, -0.155, 2.960)], 0.004, skin_light)
    tube(f"PliegueOjo_{side}", [(side * 0.045, -0.151, 2.947), (side * 0.074, -0.160, 2.938), (side * 0.105, -0.149, 2.946)], 0.0025, skin_shadow)
    tube(f"Ceja_{side}", [(side * 0.030, -0.154, 3.010), (side * 0.075, -0.166, 3.022), (side * 0.125, -0.148, 3.008)], 0.007, hair)
    for strand in range(5):
        tube(f"CejaHebra_{side}_{strand}", [(side * (0.036 + strand * 0.018), -0.160, 3.012), (side * (0.052 + strand * 0.018), -0.168, 3.020)], 0.0025, hair_light)
ellipsoid("NarizPuente", (0, -0.155, 2.935), (0.027, 0.030, 0.062), skin)
ellipsoid("NarizPunta", (0, -0.192, 2.885), (0.033, 0.036, 0.026), skin)
ellipsoid("Columela", (0, -0.204, 2.868), (0.012, 0.014, 0.016), skin)
for side in (-1, 1):
    ellipsoid(f"AlaNariz_{side}", (side * 0.030, -0.184, 2.877), (0.016, 0.020, 0.014), skin)
    ellipsoid(f"FosaNasal_{side}", (side * 0.026, -0.198, 2.868), (0.009, 0.006, 0.005), skin_shadow)
    tube(f"SurcoNasolabial_{side}", [(side * 0.043, -0.158, 2.845), (side * 0.055, -0.153, 2.820), (side * 0.058, -0.145, 2.800)], 0.0025, skin_shadow)
tube("LabioSuperior", [(-0.058, -0.148, 2.805), (-0.020, -0.169, 2.813), (0, -0.174, 2.808), (0.020, -0.169, 2.813), (0.058, -0.148, 2.805)], 0.007, lip)
ellipsoid("LabioInferiorVolumen", (0, -0.158, 2.789), (0.043, 0.014, 0.012), lip)
tube("LabioInferior", [(-0.052, -0.151, 2.794), (0, -0.170, 2.785), (0.052, -0.151, 2.794)], 0.006, lip)
tube("Sonrisa", [(-0.055, -0.159, 2.801), (0, -0.176, 2.794), (0.055, -0.159, 2.801)], 0.003, skin_shadow)
tube("Philtrum", [(0, -0.166, 2.835), (0, -0.171, 2.820)], 0.003, skin_shadow)

# Cabello: casquete, degradado y mechones individuales.
ellipsoid("Hair", (0, 0.012, 3.075), (0.183, 0.158, 0.105), hair, 48, 28)
for side in (-1, 1):
    ellipsoid(f"Patilla_{side}", (side * 0.176, -0.020, 2.985), (0.024, 0.036, 0.070), hair)
    tube(f"Degradado_{side}", [(side * 0.181, -0.025, 3.045), (side * 0.184, -0.020, 3.005), (side * 0.170, -0.015, 2.965)], 0.009, hair)
for index, x in enumerate((-0.14, -0.105, -0.07, -0.035, 0.0, 0.035, 0.07, 0.105, 0.14)):
    tube(f"MechonFrontal_{index}", [(x, -0.120, 3.095), (x + 0.018, -0.145, 3.055), (x + 0.040, -0.132, 3.015)], 0.007, hair if index % 2 else hair_light)
for index in range(12):
    angle = math.pi * (0.12 + 0.76 * index / 11)
    x = 0.165 * math.cos(angle)
    y = 0.135 * math.sin(angle)
    tube(f"MechonSuperior_{index}", [(x, y, 3.105), (x * 0.82, y * 0.88, 3.165), (x * 0.45 - 0.025, y * 0.55, 3.185)], 0.005, hair if index % 3 else hair_light)

# Escudo, número y detalles de camiseta.
shield("PortugalCrest", (0.225, -0.252, 2.30), 0.78)
front_text("JerseyNumber7", "7", (0, -0.270, 2.12), 0.27, number_mat)
front_text("JerseyLabel", "PORTUGAL", (0, -0.250, 2.39), 0.050, number_mat)
front_text("JerseyMaker", "ESTUDIANTE", (0, -0.258, 1.88), 0.034, number_mat)

# Cámara y luz de estudio.
bpy.ops.object.camera_add(location=(3.9, -7.4, 2.85))
camera = bpy.context.object
camera.name = "Camera"
camera.rotation_euler = (Vector((0, 0, 1.62)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 68
bpy.context.scene.camera = camera
bpy.ops.object.light_add(type="AREA", location=(-3.5, -4.5, 5.5))
bpy.context.object.name = "KeyLight"
bpy.context.object.data.energy = 950
bpy.context.object.data.shape = "DISK"
bpy.context.object.data.size = 4.0
bpy.ops.object.light_add(type="AREA", location=(4.0, -2.0, 3.6))
bpy.context.object.name = "FillLight"
bpy.context.object.data.energy = 520
bpy.context.object.data.size = 3.0
bpy.ops.object.light_add(type="AREA", location=(1.0, 4.0, 4.8))
bpy.context.object.name = "RimLight"
bpy.context.object.data.energy = 1100
bpy.context.object.data.size = 3.0
world = bpy.data.worlds.new("World") if not bpy.data.worlds else bpy.data.worlds[0]
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.10, 0.14, 0.20, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
bpy.context.scene.world = world
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.08
scene.cycles.adaptive_min_samples = 4
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = -0.10
scene.render.resolution_x = 900
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = OUTPUT
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
bpy.ops.render.render(write_still=True)

# Render de detalle del rostro con la misma escena.
camera.location = (1.15, -3.15, 3.02)
camera.rotation_euler = (Vector((0, -0.02, 2.91)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 92
scene.render.resolution_x = 900
scene.render.resolution_y = 900
scene.cycles.samples = 12
scene.render.filepath = DETAIL_OUTPUT
bpy.ops.render.render(write_still=True)

# Detalle de las manos cruzadas y de los cinco dedos de cada una.
camera.location = (0.65, -1.65, 2.28)
camera.rotation_euler = (Vector((0, -0.43, 2.04)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 88
scene.render.resolution_x = 900
scene.render.resolution_y = 700
scene.cycles.samples = 12
scene.render.filepath = HANDS_OUTPUT
bpy.ops.render.render(write_still=True)

# Métricas de malla evaluada, curvas, detalle y simetría macroscópica.
depsgraph = bpy.context.evaluated_depsgraph_get()
rows = []
triangles = 0
vertices = 0
curves = 0
for obj in scene.objects:
    if obj.type not in {"MESH", "CURVE"}:
        continue
    if obj.type == "CURVE":
        curves += 1
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    obj_triangles = sum(max(0, len(poly.vertices) - 2) for poly in mesh.polygons)
    triangles += obj_triangles
    vertices += len(mesh.vertices)
    rows.append({
        "name": obj.name,
        "type": obj.type,
        "materials": [mat.name for mat in obj.data.materials],
        "triangles": obj_triangles,
        "vertices": len(mesh.vertices),
    })
    evaluated.to_mesh_clear()

# Comprobación reproducible de pares anatómicos: centros y tamaños reflejados.
paired_prefixes = ("Muslo_", "Rodilla_", "Pantorrilla_", "Calceta_", "Brazo_", "Antebrazo_", "Mano_", "Pomulo_", "Oreja_", "OjoBlanco_", "Iris_", "Pupila_", "AlaNariz_", "AnguloMandibular_")
symmetry_checks = []
for obj in scene.objects:
    if obj.type not in {"MESH", "CURVE"} or not obj.name.startswith(paired_prefixes):
        continue
    for suffix in ("_1", "_-1"):
        if obj.name.endswith(suffix):
            mirrored = scene.objects.get(obj.name[:-len(suffix)] + ("_-1" if suffix == "_1" else "_1"))
            if mirrored is None:
                continue
            a = obj.matrix_world.translation
            b = mirrored.matrix_world.translation
            size_a, size_b = obj.dimensions, mirrored.dimensions
            symmetry_checks.append({
                "pair": [obj.name, mirrored.name],
                "center_error": abs(b.x + a.x) + abs(b.y - a.y) + abs(b.z - a.z),
                "size_error": abs(size_b.x - size_a.x) + abs(size_b.y - size_a.y) + abs(size_b.z - size_a.z),
            })
symmetry_max_center_error = max((check["center_error"] for check in symmetry_checks), default=0.0)
symmetry_max_size_error = max((check["size_error"] for check in symmetry_checks), default=0.0)

# Medidas anatómicas sobre geometría evaluada en coordenadas de mundo.
def object_bounds(name):
    obj = scene.objects[name]
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    points = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
    evaluated.to_mesh_clear()
    return ([min(point[i] for point in points) for i in range(3)], [max(point[i] for point in points) for i in range(3)])

sole_min, _ = object_bounds("Suela_-1")
_, hair_max = object_bounds("Hair")
head_min, head_max = object_bounds("Head")
neck_min, neck_max = object_bounds("Cuello")
sleeve_min, _ = object_bounds("Manga_-1")
_, sleeve_max = object_bounds("Manga_1")
thigh_min, _ = object_bounds("Muslo_-1")
_, sole_max = object_bounds("Suela_-1")
H = hair_max[2] - sole_min[2]
anatomical_ratios = {
    "head_height": (head_max[2] - head_min[2]) / H,
    "shoulder_width": (sleeve_max[0] - sleeve_min[0]) / H,
    "neck_to_head_width": (neck_max[0] - neck_min[0]) / (head_max[0] - head_min[0]),
    "knee_height": (thigh_min[2] - sole_min[2]) / H,
    "foot_length": (sole_max[1] - sole_min[1]) / H,
}

metadata = {
    "label": LABEL,
    "variant": VARIANT,
    "object_count": len(rows),
    "rows": rows,
    "triangles": triangles,
    "vertices": vertices,
    "curves": curves,
    "hair_strands": sum(row["name"].startswith("Mechon") for row in rows),
    "detail_parts": sum(row["name"].startswith(("Dedo_", "LenguaBota_", "CejaHebra_", "Mechon")) for row in rows),
    "camera": scene.camera is not None,
    "lights": sum(obj.type == "LIGHT" for obj in scene.objects),
    "render_size": [900, 1000],
    "detail_render_size": [900, 900],
    "hands_render_size": [900, 700],
    "finger_segments": sum(row["name"].startswith(("Dedo_", "Pulgar_")) and row["name"][-1:].isdigit() for row in rows),
    "muscles": sum(row["name"].startswith("Musculo_") for row in rows),
    "symmetry_pairs": len(symmetry_checks),
    "symmetry_max_center_error": symmetry_max_center_error,
    "symmetry_max_size_error": symmetry_max_size_error,
    "symmetry_checks": symmetry_checks,
    "reference": "static/references/cr7_reference.jpg",
    "reference_pose": "arms_crossed",
    "identity_claim": False,
    "identity_verified": False,
    "anatomy": "adult_stylized_refined",
    "anatomical_ratios": anatomical_ratios,
    "head_height": 0.46,
    "body_height": 3.12,
    "editor": EDITOR,
}
with open(METADATA, "w", encoding="utf-8") as handle:
    json.dump(metadata, handle, ensure_ascii=False, indent=2)
