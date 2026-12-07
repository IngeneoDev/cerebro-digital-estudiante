"""Rig de cámara e iluminación idéntico para A/B. No guarda por sí solo."""
import bpy, math
from mathutils import Vector

VIEWS = {
 'front':      {'loc':(0.0,-2.66,2.905),'tgt':(0.0,0.0,2.893),'lens':85},
 'three_quarter':{'loc':(-1.90,-1.90,2.955),'tgt':(0.0,0.0,2.893),'lens':85},
 'profile':    {'loc':(-2.62,-0.10,2.925),'tgt':(0.0,0.0,2.893),'lens':85},
 'eyes':       {'loc':(-0.16,-0.98,2.918),'tgt':(0.0,-0.03,2.900),'lens':85},
 'nose_mouth': {'loc':(-0.75,-0.80,2.792),'tgt':(0.0,-0.08,2.800),'lens':85},
 'jaw_neck':   {'loc':(-1.95,-0.75,2.760),'tgt':(0.0,-0.01,2.780),'lens':85},
}
CLOSE = {'eyes','nose_mouth','jaw_neck'}

def clear_lights():
    for o in [o for o in bpy.context.scene.objects if o.type=='LIGHT']:
        bpy.data.objects.remove(o,do_unlink=True)

def add_area(name,loc,energy,size,color=(1,1,1)):
    d=bpy.data.lights.new(name,'AREA'); d.energy=energy; d.size=size; d.color=color
    o=bpy.data.objects.new(name,d); bpy.context.scene.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector((0,0,2.9))-o.location).to_track_quat('-Z','Y').to_euler()
    return o

def rig():
    clear_lights()
    add_area('AB_Key',(-2.30,-2.65,3.65),260,2.4,(1.0,0.965,0.925))
    add_area('AB_Fill',(2.55,-2.35,3.15),95,3.0,(0.90,0.945,1.0))
    add_area('AB_Rim',(0.55,2.75,3.85),190,2.2,(1.0,1.0,1.0))
    sc=bpy.context.scene; w=sc.world; w.use_nodes=True
    bg=w.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(0.022,0.028,0.040,1); bg.inputs['Strength'].default_value=0.55
    sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=0.0
    sc.cycles.use_denoising=False; sc.cycles.adaptive_threshold=0.015

def setup(res_x,res_y,samples):
    sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.device='CPU'
    sc.cycles.samples=samples; sc.cycles.use_adaptive_sampling=True
    sc.render.resolution_x=res_x; sc.render.resolution_y=res_y; sc.render.resolution_percentage=100
    sc.render.film_transparent=False
    c=sc.camera; c.data.type='PERSP'; c.data.sensor_fit='VERTICAL'; c.data.sensor_height=24

def shoot(view,path):
    sc=bpy.context.scene; v=VIEWS[view]; c=sc.camera
    c.data.lens=v['lens']; c.location=v['loc']
    c.rotation_euler=(Vector(v['tgt'])-Vector(v['loc'])).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=str(path); bpy.ops.render.render(write_still=True)
