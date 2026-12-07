"""CR7 v7.2 - anatomia facial. Iteracion 3: malla unica craneo+cara, rasgos
labrados con control craneometrico, ojos visibles y verificados por raycast,
parpados en banda, cabello por mechones orientados.

No declara identidad ni realismo. Las pruebas estructurales solo descartan
defectos concretos (ojos tapados, agujeros, proporcion, etc.).
"""
import bpy, bmesh, json, math, hashlib, shutil, random
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix

ROOT = Path('/home/user/estudiante'); OUT = ROOT/'results/cr7_v7_2'
SRC = ROOT/'results/cr7_v7_1/CR7_v7_1.blend'; BLEND = OUT/'CR7_v7_2.blend'
if BLEND.exists(): BLEND.unlink()
bpy.ops.wm.open_mainfile(filepath=str(SRC)); sc = bpy.context.scene

# ------------------------------------------------------------------ limpieza
headcols = {'Cabeza_v7_1', 'Cabeza_v7_2'}
removed = []
prefixes = ('Head', 'Menton', 'AnguloMandibular_', 'Pomulo_', 'Oreja_', 'Helix_', 'Antihelix_', 'Lobulo',
 'Ojo_', 'Eye_', 'Iris_', 'Pupila_', 'Cornea_', 'Parpado', 'Pliegue_', 'Pestana_', 'Lash_', 'Ceja_',
 'Brow_', 'Nariz', 'AlaNariz_', 'FosaNasal_', 'Surco', 'Labio', 'Hair', 'Patilla_', 'Side_', 'Mechon',
 'Strand_', 'Degradado_', 'Esternocleidomastoideo_', 'Cuello', 'Neck', 'Tragus', 'Concha_', 'Craneo_',
 'FaceV72')
for o in list(sc.objects):
    if o.name.startswith(prefixes) or any(c.name in headcols for c in o.users_collection):
        removed.append(o.name); bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c.name in headcols: bpy.data.collections.remove(c)
col = bpy.data.collections.new('Cabeza_v7_2'); sc.collection.children.link(col)

# ------------------------------------------------------------------ material piel
# El material heredado acumulo nodos de bump en ejecuciones anteriores: se limpia.
skin = bpy.data.materials['Piel']
nt = skin.node_tree
for n in list(nt.nodes):
    if n.type in ('BUMP', 'TEX_NOISE', 'TEX_VORONOI', 'VALTORGB') and n != nt.nodes.get('Principled BSDF'):
        nt.nodes.remove(n)
b = nt.nodes['Principled BSDF']
b.inputs['Base Color'].default_value = (0.40, 0.245, 0.175, 1.0)
b.inputs['Roughness'].default_value = 0.56
b.inputs['Subsurface Weight'].default_value = 0.10
b.inputs['Subsurface Radius'].default_value = (0.012, 0.0035, 0.0018)
b.inputs['Subsurface Scale'].default_value = 1.0
if 'Coat Weight' in b.inputs:
    b.inputs['Coat Weight'].default_value = 0.04; b.inputs['Coat Roughness'].default_value = 0.5
# micro-relieve muy sutil para que no parezca plastico
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 900.0
noise.inputs['Detail'].default_value = 2.0
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.035
bump.inputs['Distance'].default_value = 0.0006
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])

def newmat(name, base, rough=.45, sss=0.0, coat=0.0, sheen=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*base, 1); p.inputs['Roughness'].default_value = rough
    for k, v in (('Subsurface Weight', sss), ('Coat Weight', coat), ('Sheen Weight', sheen)):
        if k in p.inputs: p.inputs[k].default_value = v
    return m

m_scl = newmat('Esclera v72', (0.40, 0.37, 0.33), .35, coat=.10)
m_iris = newmat('Iris v72', (0.045, 0.024, 0.010), .48, coat=.12)
m_pup = newmat('Pupila v72', (0.001, 0.001, 0.0015), .30, coat=.25)
m_hair = newmat('Cabello v72', (0.013, 0.009, 0.007), .52, sheen=.12)
m_brow = newmat('Ceja v72', (0.010, 0.007, 0.005), .52)
m_lash = newmat('Pestanas v72', (0.030, 0.022, 0.018), .50)
m_lip = newmat('Labios v72', (0.33, 0.135, 0.115), .38, sss=.10)
m_lid = newmat('Parpado borde v72', (0.30, 0.185, 0.145), .55)

# ------------------------------------------------------------------ craneo
CTRL = np.array([
 [2.652, .055, .048, .052], [2.661, 0.074, .056, .062], [2.676, 0.088, .062, .075],
 [2.700, 0.105, .072, .090], [2.725, 0.118, .080, .102], [2.750, 0.131, .088, .111],
 [2.775, 0.143, .093, .118], [2.800, 0.159, .099, .124], [2.825, 0.167, .102, .129],
 [2.850, 0.173, .104, .133], [2.872, 0.178, .106, .136], [2.892, 0.181, .107, .138],
 [2.912, 0.182, .107, .140], [2.932, 0.183, .107, .141], [2.952, 0.183, .106, .142],
 [2.976, 0.182, .104, .142], [3.000, 0.179, .101, .140], [3.024, .162, .097, .137],
 [3.048, .155, .092, .132], [3.072, .145, .086, .126], [3.096, .131, .078, .116],
 [3.118, .113, .068, .103], [3.136, .090, .058, .086], [3.150, .058, .044, .066],
 [3.160, .022, .020, .032]])

def pchip(xk, yk, x):
    h = np.diff(xk); d = np.diff(yk)/h; m = np.zeros_like(yk)
    m[0] = d[0]; m[-1] = d[-1]
    for i in range(1, len(xk)-1):
        if d[i-1]*d[i] <= 0: m[i] = 0
        else:
            w1 = 2*h[i]+h[i-1]; w2 = h[i]+2*h[i-1]
            m[i] = (w1+w2)/(w1/d[i-1]+w2/d[i])
    idx = np.clip(np.searchsorted(xk, x)-1, 0, len(xk)-2); t = (x-xk[idx])/h[idx]
    return ((2*t**3-3*t**2+1)*yk[idx]+(t**3-2*t**2+t)*h[idx]*m[idx]
            + (-2*t**3+3*t**2)*yk[idx+1]+(t**3-t**2)*h[idx]*m[idx+1])

XS = np.linspace(2.652, 3.160, 2000)
PX = pchip(CTRL[:, 0], CTRL[:, 1], XS)
FY = pchip(CTRL[:, 0], CTRL[:, 2], XS)
BY = pchip(CTRL[:, 0], CTRL[:, 3], XS)
def prof(z):
    i = int(np.clip(np.searchsorted(XS, z), 0, len(XS)-1))
    return PX[i], FY[i], BY[i]

def gauss(x, z, cx, cz, sx, sz):
    return np.exp(-(((x-cx)/sx)**2+((z-cz)/sz)**2))

def smoothstep(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)

EYE_X, EYE_Z, EYE_R = 0.0640, 2.9210, 0.0262

def feature(x, z):
    """Desplazamiento frontal (positivo = hacia -y, hacia el observador)."""
    ax = np.abs(x); f = np.zeros_like(x)
    # orbita y cresta superciliar
    f += 0.0058*gauss(ax, z, .054, 2.9430, .030, .0095)
    f -= 0.0090*gauss(ax, z, EYE_X, EYE_Z, .0250, .0135)
    f -= 0.0020*gauss(ax, z, EYE_X, EYE_Z-.0185, .020, .0055)
    f += 0.0018*gauss(x, z, 0, 2.966, .016, .019)
    f -= 0.0008*gauss(ax, z, .118, 2.980, .018, .026)
    # nariz
    r_w = 0.0115+0.0195*smoothstep(2.950, 2.795, z)
    r_a = 0.060*smoothstep(2.995, 2.815, z)*(z < 2.972)    # piramide nasal
    f += np.exp(-(x/r_w)**2)*r_a
    f += 0.0180*gauss(x, z, 0, 2.7995, .0195, .0165)      # punta esferica
    f += 0.0095*(gauss(ax, z, .0360, 2.790, .0115, .0090)
               + gauss(ax, z, .0365, 2.801, .0095, .0105)) # alas
    f -= 0.0085*(gauss(ax, z, .0240, 2.7875, .0055, .0046)) # fosas
    f -= 0.0035*(gauss(ax, z, .0085, 2.7815, .0032, .0062)) # columela
    # surco nasolabial: depresion oblicua desde el ala al angulo de la boca
    nls = np.exp(-(((ax-0.0365)/0.0068)**2+((z-2.7920)/0.0180)**2))
    f -= 0.0030*nls
    # pomulos y hueco submalar
    f += 0.0115*gauss(ax, z, .0920, 2.872, .0240, .0165)
    f += 0.0062*gauss(ax, z, .122, 2.856, .0140, .020)
    f -= 0.0032*gauss(ax, z, .064, 2.830, .015, .017)
    # maxilar y labios
    f += 0.0056*gauss(x, z, 0, 2.775, .045, .036)
    f -= 0.0028*(gauss(x, z, -.0062, 2.7675, .0025, .012)
               + gauss(x, z, .0062, 2.7675, .0025, .012))
    f += 0.0036*gauss(x, z, 0, 2.7565, .0285, .0080)
    f += 0.0040*gauss(x, z, 0, 2.7375, .0235, .0090)
    f -= 0.0034*np.exp(-((z-2.7470)/.0034)**2)*np.exp(-(x/.040)**8)
    f -= 0.0045*np.exp(-((z-2.7470)/.0046)**2)*np.exp(-((ax-.0420)/.0060)**2)
    f -= 0.0028*gauss(x, z, 0, 2.7090, .034, .0080)
    f += 0.0072*gauss(x, z, 0, 2.6880, .030, .018)
    f -= 0.0012*gauss(x, z, 0, 2.6825, .012, .0065)
    # borde mandibular: cresta estrecha que separa cara y cuello
    f += 0.0052*gauss(ax, z, .088, 2.7235, .030, .0085)
    f += 0.0040*gauss(ax, z, .105, 2.7080, .022, .0125)
    # angulo gonial: ligero ensanche hacia fuera y atras en la esquina
    f += 0.0034*gauss(ax, z, .115, 2.7160, .016, .0140)
    # plano del masetero: rechazo hacia fuera (reduce el efecto cono)
    f += 0.0022*gauss(ax, z, .086, 2.7600, .022, .030)
    return f*1.20

def surf_point(x, z):
    """Coordenada Y de la piel en (x,z). Formula UNICA compartida con la malla."""
    hx, FD, BD = prof(z)
    r = min(1.0, abs(x)/hx)
    cy = math.sqrt(max(0.0, 1-r*r))          # cy=1 en el centro del frente
    w = float(smoothstep(-0.10, 0.70, cy))**1.0
    disp = float(feature(np.array([x]), np.array([z]))[0])
    return -FD*cy - disp*w

# ------------------------------------------------------------------ malla cabeza
SEG, RINGS = 224, 260
verts, faces = [], []
for r in range(RINGS+1):
    z = 2.652+(3.160-2.652)*r/RINGS
    hx, FD, BD = prof(z)
    for i in range(SEG):
        a = 2*math.pi*i/SEG-math.pi                  # a=0 en el centro del frente
        cx, cy = math.sin(a), math.cos(a)            # cy=+1 en el frente
        px = hx*math.copysign(abs(cx)**0.90, cx)
        depth = FD if cy >= 0 else BD
        py = -depth*cy*abs(cy)**0.0
        py = -depth*(abs(cy)**0.90)*math.copysign(1.0, cy)
        w = float(smoothstep(-0.10, 0.70, cy))**1.0
        disp = float(feature(np.array([px]), np.array([z]))[0])
        verts.append((px, py-disp*w, z))
for r in range(RINGS):
    for i in range(SEG):
        j = (i+1) % SEG
        faces.append((r*SEG+i, r*SEG+j, (r+1)*SEG+j, (r+1)*SEG+i))
bot = len(verts); verts.append((0.0, 0.0, 2.652))
top = len(verts); verts.append((0.0, 0.0, 3.160))
for i in range(SEG):
    j = (i+1) % SEG
    faces.append((bot, j, i)); faces.append((top, RINGS*SEG+i, RINGS*SEG+j))
me = bpy.data.meshes.new('HeadV72Mesh'); me.from_pydata(verts, [], faces); me.update()
bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(me); bm.free()
head = bpy.data.objects.new('HeadV72', me); col.objects.link(head); head.data.materials.append(skin)
for p in me.polygons: p.use_smooth = True

# ------------------------------------------------------------------ cuello
SEGN, RINGSN = 96, 70
z0, z1 = 2.420, 2.800
vv, ff = [], []
for r in range(RINGSN+1):
    t = r/RINGSN; z = z0+(z1-z0)*t
    # radio: ancho abajo (base del cuello), estrecho a media altura, ensancha al cráneo
    rad_x = 0.074-0.012*float(smoothstep(0.0, 0.55, t))+0.062*float(smoothstep(0.72, 1.0, t))**1.3
    rad_y = 0.074-0.016*float(smoothstep(0.0, 0.55, t))+0.050*float(smoothstep(0.75, 1.0, t))**1.3
    for i in range(SEGN):
        th = 2*math.pi*i/SEGN
        px = rad_x*math.sin(th)
        py = 0.012-rad_y*math.cos(th)
        # esternocleidomastoideo: cordon oblicuo desde la mastoides al esternon
        fwd = max(0.0, -math.cos(th))
        scm = 0.0042*np.exp(-((abs(px)-0.050)/0.022)**2)*float(smoothstep(2.46, 2.58, z))*float(smoothstep(2.78, 2.66, z))
        # nuez
        adam = 0.0026*np.exp(-(px/0.010)**2)*float(smoothstep(2.575, 2.615, z))*float(smoothstep(2.66, 2.63, z))
        py -= (scm+adam)*fwd
        vv.append((px, py, z))
for r in range(RINGSN):
    for i in range(SEGN):
        j = (i+1) % SEGN
        ff.append((r*SEGN+i, r*SEGN+j, (r+1)*SEGN+j, (r+1)*SEGN+i))
m = bpy.data.meshes.new('NeckV72Mesh'); m.from_pydata(vv, [], ff); m.update()
bm = bmesh.new(); bm.from_mesh(m); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(m); bm.free()
neck = bpy.data.objects.new('NeckV72', m); col.objects.link(neck); neck.data.materials.append(skin)
for p in m.polygons: p.use_smooth = True
sol = neck.modifiers.new('NeckSolid', 'SOLIDIFY'); sol.thickness = 0.005; sol.offset = -1

# ------------------------------------------------------------------ ojos
def obj_new(name, mesh, mat):
    o = bpy.data.objects.new(name, mesh); col.objects.link(o); o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    return o

def sphere_mesh(name, r, seg=64, ring=40):
    m = bpy.data.meshes.new(name)
    bm2 = bmesh.new(); bmesh.ops.create_uvsphere(bm2, u_segments=seg, v_segments=ring, radius=r)
    bm2.to_mesh(m); bm2.free(); return m

def cap_front(mesh, frac):
    """Conserva el casquete frontal: caras cuyo centro esta a menos de frac*r del polo frontal."""
    r = max(abs(v.co.y) for v in mesh.vertices)
    bm3 = bmesh.new(); bm3.from_mesh(mesh)
    kill = [f for f in bm3.faces if f.calc_center_median().y > -frac*r]
    bmesh.ops.delete(bm3, geom=kill, context='FACES')
    bm3.to_mesh(mesh); bm3.free()
    assert len(mesh.vertices) > 0, 'casquete vacio'

eye_centers = {}
for s in (-1, 1):
    xs = s*EYE_X
    yface = surf_point(xs, EYE_Z)
    yc = yface+EYE_R*0.72 + 0.0090          # el polo frontal asoma ~6 mm por delante de la piel
    ctr = Vector((xs, yc, EYE_Z))
    eye_centers[s] = ctr
    ball = sphere_mesh(f'Eye_{s}Mesh', EYE_R)
    ball.transform(Matrix.Translation(ctr)); obj_new(f'Ojo_{s}', ball, m_scl)
    for nm, mat, rr, push in ((f'Iris_{s}', m_iris, EYE_R*0.58, 0.00015),
                              (f'Pupila_{s}', m_pup, EYE_R*0.24, 0.00040)):
        mcap = sphere_mesh(nm+'Mesh', rr)
        cap_front(mcap, 0.80)                    # casquete frontal (alrededor del polo -Y)
        front = yc-math.sqrt(max(0.0, EYE_R**2-rr**2))
        mcap.transform(Matrix.Translation(Vector((xs, front+push, EYE_Z))))
        obj_new(nm, mcap, mat)
    # parpados en banda: superior 24..74 grados, inferior -72..-24; apertura de ~10 mm
    def lid(name, lo, hi, span, thick, mat=skin, scale=1.12):
        R = EYE_R*scale; SE, RI = 110, 12
        vv2, ff2 = [], []
        for ir in range(RI+1):
            bb = math.radians(lo+(hi-lo)*ir/RI)
            for ia in range(SE+1):
                aa = -math.radians(span)+2*math.radians(span)*ia/SE
                # el borde libre (fila 0) se adelanta para cubrir un poco el globo
                bulge = 0.0032*math.exp(-((ir)/3.0)**2)*math.cos(aa)**2
                d = Vector((math.sin(aa)*math.cos(bb), -math.cos(aa)*math.cos(bb), math.sin(bb)))
                vv2.append(ctr+d*R+Vector((0,-bulge,0)))
        for ir in range(RI):
            for ia in range(SE):
                a = ir*(SE+1)+ia
                ff2.append((a, a+1, a+SE+2, a+SE+1))
        mm = bpy.data.meshes.new(name+'Mesh'); mm.from_pydata([tuple(v) for v in vv2], [], ff2); mm.update()
        o = obj_new(name, mm, mat)
        so = o.modifiers.new('solid', 'SOLIDIFY'); so.thickness = thick; so.offset = 0
        return o
    lid(f'ParpadoSuperior_{s}', 8, 70, 96, 0.0028, m_lid, 1.12)
    lid(f'ParpadoInferior_{s}', -70, -8, 94, 0.0024, m_lid, 1.11)
    # pestanas superiores: nacen en el borde del parpado (radio 1.10), no del globo
    rnd = random.Random(11+s)
    for k in range(64):
        t = k/63; aa = -math.radians(86)+math.radians(172)*t
        bb = math.radians(9)
        d = Vector((math.sin(aa)*math.cos(bb), -math.cos(aa)*math.cos(bb), math.sin(bb)))
        p0 = ctr+d*EYE_R*1.12
        L = rnd.uniform(.0040, .0072)
        tip = p0+Vector((0.16*math.sin(aa), -0.30, 0.95))*L
        mid = (p0+tip)/2+Vector((0, -0.0006, 0.0010))
        cu = bpy.data.curves.new(f'Lash_{s}_{k}', 'CURVE'); cu.dimensions = '3D'
        cu.bevel_depth = 0.00038; cu.bevel_resolution = 1
        sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
        for bp, co in zip(sp.bezier_points, (p0, mid, tip)):
            bp.co = co; bp.handle_left_type = bp.handle_right_type = 'AUTO'
        o = bpy.data.objects.new(f'Pestana_{s}_{k}', cu); col.objects.link(o); o.data.materials.append(m_lash)

# ------------------------------------------------------------------ cejas
for s in (-1, 1):
    rnd = random.Random(23+s)
    for k in range(110):
        t = k/109; x = (0.022+0.082*t)*s
        zc = 2.9425+0.0070*math.sin(math.pi*min(1, t*1.0))-0.0065*t**1.8
        y = surf_point(x, zc)-0.0008
        L = 0.0060*(0.35+0.65*math.sin(math.pi*t))*(0.8+0.4*random.Random(k*7+s).random())
        p0 = Vector((x, y+0.0003, zc-L*0.22))
        p1 = Vector((x+s*0.0024, y-0.0009, zc+L*0.30))
        p2 = Vector((x+s*0.0064, y+0.0002, zc+L*0.70))
        cu = bpy.data.curves.new(f'Brow_{s}_{k}', 'CURVE'); cu.dimensions = '3D'
        cu.bevel_depth = 0.00135; cu.bevel_resolution = 1
        sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
        for bp, co in zip(sp.bezier_points, (p0, p1, p2)):
            bp.co = co; bp.handle_left_type = bp.handle_right_type = 'AUTO'
        o = bpy.data.objects.new(f'Ceja_{s}_{k}', cu); col.objects.link(o); o.data.materials.append(m_brow)
    for k in range(7):
        x = s*(0.168-0.0025*k); z0 = 2.9550; z1 = 2.9120-0.0025*k
        y0 = surf_point(x, z0); y1 = surf_point(x, z1)
        cu = bpy.data.curves.new(f'Side_{s}_{k}', 'CURVE'); cu.dimensions = '3D'
        cu.bevel_depth = 0.0013; cu.bevel_resolution = 2
        sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
        for bp, co in zip(sp.bezier_points, ((x, y0-0.0004, z0), (x+0.002, y1+0.004, (z0+z1)/2), (x+0.001, y1+0.009, z1))):
            bp.co = co; bp.handle_left_type = bp.handle_right_type = 'AUTO'
        o = bpy.data.objects.new(f'Patilla_{s}_{k}', cu); col.objects.link(o); o.data.materials.append(m_hair)

# ------------------------------------------------------------------ labios (superficie)
def lip_surface():
    """Labio superior e inferior como superficies de revolución siguiendo un
    arco, no como cordones: cada uno es un tubo elíptico achatado."""
    def lip(upper):
        SEG_L, RING_L = 64, 16
        vv, ff = [], []
        for i in range(SEG_L):
            u = -1+2*i/(SEG_L-1)
            x = u*0.0500
            zc = (2.7535+0.0034*math.cos(u*math.pi*0.5)-0.0015*math.exp(-(u/0.11)**2)) if upper else \
                 (2.7295-0.0042*math.cos(u*math.pi*0.5)+0.0013*math.exp(-(u/0.12)**2))
            # ancho vertical del labio: 5-7 mm, cero en las comisuras
            half_h = (0.0030 if upper else 0.0036)*max(0.10, math.cos(u*math.pi*0.5))
            # la superficie del labio se apoya en la cara, ligeramente adelantada
            y0 = surf_point(x, zc)-0.0010
            for k in range(RING_L):
                ang = 2*math.pi*k/RING_L
                # elipsoide aplastado en profundidad: 5 mm de salida, 4 mm de alto
                dz = half_h*math.sin(ang)
                dy = -0.0009*math.cos(ang)
                vv.append((x, y0+dy, zc+dz))
        for i in range(SEG_L-1):
            for k in range(RING_L):
                k2 = (k+1) % RING_L
                ff.append((i*RING_L+k, i*RING_L+k2, (i+1)*RING_L+k2, (i+1)*RING_L+k))
        for i, side in ((0, -1), (SEG_L-1, 1)):
            vv.append((side*0.0460, surf_point(side*0.0460, 2.7420)-0.0005, 2.7420))
            cidx = len(vv)-1
            for k in range(RING_L):
                k2 = (k+1) % RING_L
                ff.append((i*RING_L+k, i*RING_L+k2, cidx))
        m = bpy.data.meshes.new('LipsV72Mesh'); m.from_pydata(vv, [], ff); m.update()
        bm5 = bmesh.new(); bm5.from_mesh(m)
        bmesh.ops.recalc_face_normals(bm5, faces=list(bm5.faces))
        bmesh.ops.smooth_vert(bm5, verts=bm5.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm5.to_mesh(m); bm5.free()
        o = bpy.data.objects.new('LabioSuperiorV72' if upper else 'LabioInferiorV72', m)
        col.objects.link(o); o.data.materials.append(m_lip)
        for p in m.polygons: p.use_smooth = True
        return o
    return lip(True), lip(False)

lip_surface()

# ------------------------------------------------------------------ orejas (malla solida)
# La oreja se modela como una lamina curva pegada al craneo, con helice, concha
# hundida, trago y lobulo. Es malla, no curvas sueltas.
for side in (-1, 1):
    hx, FD, BD = prof(2.860)
    xe = side*(hx+0.011)          # pabellón sobresaliendo del cráneo
    cy, cz = 0.002, 2.860
    NU, NV = 40, 28               # anillo x profundidad
    # silueta de la oreja (u: -1..1 de arriba a abajo) -> semiancho
    def ear_halfwidth(u):
        # u=1 arriba (helice), u=-1 lobulo
        base = 0.026 * math.sqrt(max(0.0, 1-u*u))
        # lobulo mas estrecho y redondeado
        if u < -0.55: base *= (1-0.55*((-u-0.55)/0.45))
        return base
    vv, ff = [], []
    for iv in range(NV+1):
        v = -1+2*iv/NV
        w = ear_halfwidth(v)
        for iu in range(NU):
            ang = math.pi*(-1+2*iu/(NU-1))
            # coordenada a lo largo de la oreja (vertical) y hacia fuera
            z = cz + 0.056*v
            # profundidad: borde exterior sobresale, concha hunde
            radial = math.cos(ang)
            # helice: reborde levantado en el borde exterior (|v| alto)
            rim = 0.0045*math.exp(-((abs(v)-0.82)/0.18)**2)
            # concha: cuenco hundido en el centro
            bowl = 0.0075*math.exp(-(v/0.42)**2)*(1-abs(radial))**1.5
            yy = cy + w*math.sin(ang)
            # trago: pequeno monticulo delante-abajo
            tragus = 0.0035*math.exp(-((v+0.35)/0.18)**2)*math.exp(-((yy-(cy+0.014))/0.008)**2)
            out = 0.0025 + 0.0050*abs(v)**1.2 + rim - bowl + tragus
            xx = xe - side*out    # borde exterior delante, centro hundido (cóncavo)
            vv.append((xx, yy, z))
    # caras: rejilla en (v, ang)
    for iv in range(NV):
        for iu in range(NU-1):
            a = iv*NU+iu
            ff.append((a, a+1, a+NU+1, a+NU))
    m = bpy.data.meshes.new(f'EarV72Mesh{side}'); m.from_pydata(vv, [], ff); m.update()
    bm4 = bmesh.new(); bm4.from_mesh(m)
    bmesh.ops.remove_doubles(bm4, verts=bm4.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm4, faces=list(bm4.faces)); bm4.to_mesh(m); bm4.free()
    ear = obj_new(f'Oreja_{side}', m, skin)
    so = ear.modifiers.new('solid', 'SOLIDIFY'); so.thickness = 0.0035; so.offset = 0
    # conducto auditivo
    bpy.ops.mesh.primitive_circle_add(vertices=24, radius=0.0075, fill_type='NGON',
        location=(xe+side*0.0015, cy+0.001, cz-0.006), rotation=(0, math.radians(90*side), 0))
    hobj = bpy.context.object; hobj.name = f'Conducto_{side}'
    for c2 in list(hobj.users_collection): c2.objects.unlink(hobj)
    col.objects.link(hobj); hobj.data.materials.append(m_pup)

# ------------------------------------------------------------------ cabello por guias
# Sin casco: cuero cabelludo oscuro y ~2400 mechones individuales con direccion,
# frecuencia y elevacion. Corte corto, peinado hacia atras, entradas temporales.
def hairline_z(th):
    # th se mide con la malla: th=0 es el FRENTE (cy=-cos th=-1)
    ax = abs(math.sin(th)); back = max(0.0, math.cos(th))
    z = 2.9985+0.0300*ax-0.0680*back**1.00
    z += 0.0105*math.exp(-((ax-0.62)/0.16)**2)
    z -= 0.0090*math.exp(-(th/0.16)**2)          # pico central
    z += 0.0042*math.sin(th*7.0+0.4)             # ondulacion amplia
    z += 0.0026*math.sin(th*19.0+1.7)            # dientes de mechones
    z += 0.0014*math.sin(th*37.0+0.9)
    # patillas: la nacencia desciende junto a las sienes
    z -= 0.0100*math.exp(-((ax-0.93)/0.07)**2)
    return float(z)

m_scalp = newmat('Cuero cabelludo v72', (0.045, 0.030, 0.022), .78)

def scalp_surface(theta, t):
    """Punto del craneo (misma convencion que la malla: frente en -Y)."""
    zh = hairline_z(theta); zt = 3.1555
    z = zh+(zt-zh)*t
    hx, FD, BD = prof(min(z, 3.156))
    cx, cy = math.sin(theta), -math.cos(theta)
    px = hx*math.copysign(abs(cx)**0.90, cx)
    depth = FD if cy >= 0 else BD
    py = -depth*math.copysign(abs(cy)**0.90, cy)
    L = math.hypot(px, py) or 1.0
    off = 0.0024
    return px+px/L*off, py+py/L*off, z

# cuero cabelludo: se mantiene SOLO como base de color bajo el mechon
HS, HR = 160, 24
hv, hf = [], []
for r in range(HR+1):
    t = r/HR
    for i in range(HS):
        th = 2*math.pi*i/HS
        px, py, z = scalp_surface(th, t)
        hv.append((px, py, z+0.0015*t))
for r in range(HR):
    for i in range(HS):
        j = (i+1) % HS
        hf.append((r*HS+i, r*HS+j, (r+1)*HS+j, (r+1)*HS+i))
hm = bpy.data.meshes.new('ScalpV72Mesh'); hm.from_pydata(hv, [], hf); hm.update()
bmh = bmesh.new(); bmh.from_mesh(hm); bmesh.ops.recalc_face_normals(bmh, faces=list(bmh.faces)); bmh.to_mesh(hm); bmh.free()
scalp = bpy.data.objects.new('CueroCabelludoV72', hm); col.objects.link(scalp); scalp.data.materials.append(m_scalp)
for p in hm.polygons: p.use_smooth = True

# mechones
rnd = random.Random(77)
N_STRANDS = 1100
for k in range(N_STRANDS):
    th = rnd.uniform(-math.pi, math.pi)
    t0 = min(0.985, rnd.random()**0.75)
    drift = rnd.uniform(-0.11, 0.11)
    segs = 5
    L = rnd.uniform(0.018, 0.040)*(0.75+0.5*t0)
    pts = []
    for j in range(segs+1):
        tt = min(1.0, t0+(1-t0)*j/segs*0.55)
        px2, py2, z2 = scalp_surface(th+drift*j/segs, tt)
        lift = 0.0012+0.0026*math.sin(math.pi*j/segs)
        pts.append((px2, py2, z2+lift+(L*0.35)*j/segs))
    # todas las guias dentro de una sola curva (mucho menos memoria que 1100 objetos)
    if k == 0:
        strand_curve = bpy.data.curves.new('HairStrandsV72', 'CURVE')
        strand_curve.dimensions = '3D'; strand_curve.bevel_depth = 0.00085
        strand_curve.bevel_resolution = 0; strand_curve.resolution_u = 1
        strand_curve.use_fill_caps = False
    sp = strand_curve.splines.new('BEZIER')
    sp.bezier_points.add(len(pts)-1)
    for bp, co in zip(sp.bezier_points, pts):
        bp.co = co; bp.handle_left_type = bp.handle_right_type = 'AUTO'

strand_obj = bpy.data.objects.new('CabelloV72', strand_curve); col.objects.link(strand_obj)
strand_obj.data.materials.append(m_hair)
# convertir a malla para reducir memoria de render
bpy.context.view_layer.objects.active = strand_obj
strand_obj.select_set(True)
bpy.ops.object.convert(target='MESH')
strand_obj = bpy.context.active_object
m_hair['mesh_strand_count'] = N_STRANDS

# ------------------------------------------------------------------ shape keys
head.shape_key_add(name='Basis')
orig = [Vector(v) for v in verts]+[Vector((0, 0, 2.652)), Vector((0, 0, 3.160))]
for name in ('Smile', 'Concentration', 'Tension', 'BrowRaise', 'EyesClosed'):
    key = head.shape_key_add(name=name)
    for i, v in enumerate(key.data):
        x, y, z = orig[i]
        if name == 'Smile':
            w = gauss(x, z, .042, 2.744, .028, .018)+gauss(x, z, -.042, 2.744, .028, .018)
            v.co = Vector((x, y-.0035*w, z+.0075*w))
        elif name == 'Concentration':
            w = gauss(x, z, 0, 2.940, .066, .016); v.co = Vector((x, y, z-.0055*w))
        elif name == 'Tension':
            w = gauss(x, z, .043, 2.744, .022, .016)+gauss(x, z, -.043, 2.744, .022, .016)
            v.co = Vector((x, y-.0032*w, z))
        elif name == 'BrowRaise':
            w = gauss(x, z, 0, 2.943, .068, .020); v.co = Vector((x, y, z+.010*w))
        elif name == 'EyesClosed':
            w = gauss(x, z, EYE_X, EYE_Z, .026, .012)+gauss(x, z, -EYE_X, EYE_Z, .026, .012)
            v.co = Vector((x, y+.004*w, z))

# ------------------------------------------------------------------ verificaciones
def raycast_iris(s):
    """Lanza un rayo desde delante del ojo hacia el iris y comprueba que el
    primer objeto golpeado es el iris (no piel ni parpado)."""
    ctr = eye_centers[s]
    origin = Vector((ctr.x, ctr.y-0.25, ctr.z))
    direction = Vector((0, 1, 0))
    deps = bpy.context.evaluated_depsgraph_get()
    hit, loc, normal, idx, obj, mat = sc.ray_cast(deps, origin, direction)
    return obj.name if hit else None

eye_counts = {nm: len(bpy.data.objects[nm].data.vertices) for nm in
              ('Ojo_-1','Iris_-1','Pupila_-1','Ojo_1','Iris_1','Pupila_1')}
assert all(v > 20 for v in eye_counts.values()), eye_counts
hits = {s: raycast_iris(s) for s in (-1, 1)}
eye_ok = all(v and v.startswith('Iris') for v in hits.values())

bm = bmesh.new(); bm.from_mesh(me); bm.edges.ensure_lookup_table()
boundary = sum(1 for e in bm.edges if e.is_boundary)
nonman = sum(1 for e in bm.edges if not e.is_manifold)
bm.free()
xs = [v[0] for v in verts]; zs = [v[2] for v in verts]
meta = {'version': '7.2', 'iteration': 3,
 'source_sha256': hashlib.sha256(SRC.read_bytes()).hexdigest(),
 'removed_objects_count': len(removed), 'head_vertices': len(verts), 'head_faces': len(faces),
 'head_non_manifold_edges': nonman, 'head_boundary_edges': boundary,
 'width_over_height': round((max(xs)-min(xs))/(max(zs)-min(zs)), 3),
 'eye_z_over_head': round((EYE_Z-2.652)/(3.160-2.652), 3),
 'iris_raycast_first_hit': {str(k): v for k, v in hits.items()}, 'iris_visible': bool(eye_ok),
 'eye_vertex_counts': eye_counts,
 'identity_verified': False, 'photorealism_verified': False}
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
meta['blend_sha256'] = hashlib.sha256(BLEND.read_bytes()).hexdigest()
(OUT/'build_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2))
print('META', json.dumps(meta, ensure_ascii=False))
