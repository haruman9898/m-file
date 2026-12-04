import bpy, bmesh, math, sys, os
from mathutils import Vector
OUT = sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else '/tmp/out'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(name, col, rough=0.5, metal=0.0, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m
OLIVE = mat('hull', (0.16, 0.18, 0.17), 0.45, 0.1)
DARK = mat('dark', (0.02, 0.02, 0.025), 0.4)
GLASS = mat('glass', (0.01, 0.015, 0.02), 0.08, 0.3)
METAL = mat('metal', (0.3, 0.3, 0.3), 0.35, 0.9)
BLADE = mat('blade', (0.03, 0.03, 0.03), 0.5)
RED = mat('red', (0.6, 0.02, 0.02), 0.5)
WHITE = mat('white', (0.85, 0.85, 0.85), 0.5)
SNOW = mat('snow', (0.9, 0.93, 0.97), 0.9)

def finish(o, m, smooth=True, sub=0):
    o.data.materials.append(m)
    if smooth: bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.shade_smooth()
    if sub:
        s = o.modifiers.new('s','SUBSURF'); s.levels=sub; s.render_levels=sub
    return o

def loft(secs, M=40):
    me = bpy.data.meshes.new('fus'); bm = bmesh.new(); rings=[]
    for (x, top, bot, w, n) in secs:
        zc=(top+bot)/2; h=(top-bot)/2; ring=[]
        for i in range(M):
            t=2*math.pi*i/M; c=math.cos(t); s=math.sin(t)
            y=w*math.copysign(abs(c)**(2/n),c); z=zc+h*math.copysign(abs(s)**(2/n),s)
            ring.append(bm.verts.new((x,y,z)))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        for i in range(M): bm.faces.new((a[i],a[(i+1)%M],b[(i+1)%M],b[i]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bm.normal_update(); bm.to_mesh(me); bm.free()
    o=bpy.data.objects.new('fus',me); sc.collection.objects.link(o); return o

# fuselage (nose +X)
secs=[(5.9,1.75,1.25,0.12,2.2),(5.5,2.35,1.0,0.55,2.4),(4.6,3.0,0.78,1.05,3),(3.4,3.2,0.75,1.28,4),
      (0.5,3.22,0.78,1.32,4),(-2.2,3.12,0.82,1.25,4),(-3.6,2.8,1.1,0.9,3),(-5.2,2.5,1.55,0.5,2.6),
      (-6.8,2.5,1.85,0.3,2.4),(-7.6,2.55,2.05,0.2,2.2)]
fus=loft(secs); finish(fus,OLIVE,sub=2)

def box(name,loc,size,m,rot=(0,0,0),sub=0,bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(location=loc,rotation=rot); o=bpy.context.object; o.name=name
    o.scale=(size[0]/2,size[1]/2,size[2]/2); bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b=o.modifiers.new('b','BEVEL'); b.width=bevel; b.segments=3
    return finish(o,m,sub=sub)
def cyl(name,a,b,r,m,v=24):
    a=Vector(a); b=Vector(b); d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=v,radius=r,depth=d.length,location=(a+b)/2)
    o=bpy.context.object; o.name=name
    o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); return finish(o,m)
def sph(name,loc,scale,m,seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=seg//2,location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; return finish(o,m)

# glazing: windshield + cabin windows + cockpit side windows
box('wind',(4.55,0,2.72),(1.3,1.9,0.5),GLASS,rot=(0,math.radians(-30),0),bevel=0.12)
for sy in (1,-1):
    box('cwin',(3.9,sy*1.04,2.62),(1.3,0.1,0.62),GLASS,bevel=0.1)
    box('cabwin',(1.5,sy*1.25,2.6),(1.3,0.06,0.6),GLASS,bevel=0.1)
    box('cabwin2',(-0.2,sy*1.25,2.6),(1.3,0.06,0.6),GLASS,bevel=0.1)
    # sliding door rail & panel lines
    box('rail',(0.2,sy*1.34,1.3),(3.6,0.06,0.07),METAL,bevel=0.01)
    box('door',(0.2,sy*1.33,1.9),(0.06,0.02,1.1) if False else (3.4,0.03,0.04),DARK,bevel=0)
    # sponson & fuel tank
    cyl('tank',(1.8,sy*1.45,1.15),(-1.4,sy*1.45,1.15),0.42,OLIVE)
    # main gear
    cyl('strut',(0.6,sy*1.25,1.0),(0.4,sy*1.7,0.15),0.07,METAL)
    sph('wheel',(0.4,sy*1.72,0.28),(0.3,0.14,0.3),DARK)
    # cockpit gunner bulge + pitot
    
sph('wheelT',(-5.8,0,0.65),(0.22,0.1,0.22),DARK); cyl('tstrut',(-5.2,0,1.6),(-5.8,0,0.7),0.05,METAL)
# engine cowling & intake
sph('cowl',(-0.2,0,3.45),(2.4,0.95,0.55),OLIVE,48)
for sy in (1,-1):
    cyl('exhaust',(-2.4,sy*0.7,3.45),(-3.1,sy*0.7,3.55),0.22,DARK)
    cyl('intake',(1.8,sy*0.7,3.45),(2.3,sy*0.7,3.45),0.26,DARK)
# FLIR turret & nose
sph('flir',(5.55,0,1.1),(0.34,0.3,0.34),DARK); sph('flirlens',(5.8,0,1.1),(0.12,0.2,0.2),GLASS)
cyl('probe',(4.8,0.95,2.9),(6.9,1.55,3.45),0.05,METAL,12)
# tail: fin, stabilizer, tail rotor
box('fin',(-7.15,0,3.35),(1.4,0.14,1.9),OLIVE,rot=(0,math.radians(18),0),bevel=0.04)
box('stab',(-6.9,0,2.3),(0.9,2.6,0.1),OLIVE,bevel=0.03)
box('finlight',(-7.8,0,4.15),(0.08,0.1,0.08),RED)
cyl('trhub',(-7.55,0.22,3.7),(-7.55,0.32,3.7),0.1,METAL)
for k in range(4):
    a=math.radians(45+k*90)
    box('trb',(-7.55,0.3,3.7+math.sin(a)*0.5),(0.22,0.02,1.0),BLADE,rot=(a-math.pi/2,0,0) if False else (a,0,0),bevel=0)
# main rotor
cyl('mast',(-0.2,0,3.8),(-0.2,0,4.75),0.14,METAL)
sph('hub',(-0.2,0,4.85),(0.45,0.45,0.2),METAL)
for k in range(4):
    a=math.radians(k*90+20)
    bpy.ops.mesh.primitive_cube_add(location=(-0.2+math.cos(a)*3.9,math.sin(a)*3.9,4.85))
    o=bpy.context.object; o.scale=(3.5,0.28,0.03); o.rotation_euler=(0,0,a)
    bpy.ops.object.transform_apply(scale=True); finish(o,BLADE,smooth=False)
    b=o.modifiers.new('b','BEVEL'); b.width=0.01
    bpy.ops.mesh.primitive_cube_add(location=(-0.2+math.cos(a)*7.2,math.sin(a)*7.2,4.86))
    t=bpy.context.object; t.scale=(0.25,0.28,0.032); t.rotation_euler=(0,0,a); bpy.ops.object.transform_apply(scale=True); finish(t,RED,smooth=False)
# red cross + stripe decals as flat boxes
for sy in (1,-1):
    box('cx1',(1.0,sy*1.335,2.2),(0.5,0.02,0.14),RED,bevel=0); box('cx2',(1.0,sy*1.335,2.2),(0.14,0.02,0.5),RED,bevel=0)
    box('plate',(1.0,sy*1.33,2.2),(0.7,0.015,0.7),WHITE,bevel=0)
# shark mouth: simple white teeth band on nose
box('mouth',(5.3,0,1.45),(0.5,0.9,0.12),WHITE,bevel=0)

# ground + light
bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,0)); g=bpy.context.object; finish(g,SNOW,smooth=False)
bpy.ops.object.select_all(action='DESELECT')
for o in list(bpy.data.objects):
    if o.name.startswith('fus'): pass
sun=bpy.data.lights.new('sun','SUN'); sun.energy=4.5; sun.angle=math.radians(1.5); sun.color=(1,0.93,0.82)
so=bpy.data.objects.new('sun',sun); sc.collection.objects.link(so); so.rotation_euler=(math.radians(52),math.radians(8),math.radians(-120))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
bg=w.node_tree.nodes['Background']; bg.inputs['Color'].default_value=(0.55,0.68,0.85,1); bg.inputs['Strength'].default_value=0.9
cam=bpy.data.cameras.new('c'); cam.lens=48; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
co.location=(14,-17,6.5); d=Vector((-0.8,0,2.5))-co.location; co.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=40; sc.cycles.use_denoising=True
sc.render.resolution_x=1280; sc.render.resolution_y=720
sc.view_settings.view_transform='AgX' if 'AgX' in [i.identifier for i in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
sc.render.filepath=OUT+'.png'; bpy.ops.render.render(write_still=True)
# GLB (heli only, no ground/light)
g.hide_viewport=True; g.select_set(False)
bpy.ops.export_scene.gltf(filepath=OUT+'.glb',export_format='GLB',use_selection=False,use_visible=True,export_apply=True)
