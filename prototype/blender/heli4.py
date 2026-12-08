import bpy, bmesh, math, sys, os
from mathutils import Vector
BAKE_RES=int(os.environ.get('BAKE_RES','2048'))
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


L_=14.85
def FX(f): return 4.93 - f*L_
def interp(tab,f):
    for (a,va),(b,vb) in zip(tab,tab[1:]):
        if a<=f<=b: return va+(vb-va)*(f-a)/(b-a) if b>a else va
    return tab[-1][1]
# side profile from blueprint (f = fraction of length from nose, z in metres)
TOP=[(0,1.33),(.01,1.5),(.022,1.72),(.04,2.0),(.06,2.33),(.085,2.7),(.11,3.0),(.13,3.16),(.198,3.0),(.273,2.9),(.42,2.9),(.5,3.05),(.59,3.25),(.67,2.92),(.75,2.7),(.84,2.57),(.87,2.57)]
BOT=[(0,1.2),(.01,1.08),(.022,.95),(.04,.82),(.06,.73),(.085,.69),(.13,.68),(.42,.68),(.5,.78),(.59,1.03),(.67,1.21),(.75,1.42),(.8,1.6),(.84,1.77),(.87,1.89)]
HW=[(0,0),(.008,.18),(.02,.42),(.04,.74),(.07,.98),(.1,1.1),(.14,1.2),(.2,1.25),(.35,1.27),(.45,1.2),(.5,1.0),(.55,.8),(.6,.6),(.65,.5),(.7,.38),(.8,.22),(.87,.17)]
fs=[0,.006,.014,.024,.036,.05,.065,.08,.1,.13,.2,.28,.35,.42,.5,.56,.6,.65,.7,.75,.8,.84,.87]
secs=[]
for f in fs:
    n=2.0 if f<.05 else (2.6 if f<.12 else (3.6 if f<.5 else 2.4))
    secs.append((FX(f),interp(TOP,f),interp(BOT,f),max(interp(HW,f),0.05),n))
fus=loft(secs,M=48); finish(fus,OLIVE,sub=2)

def attach(o,e):
    bpy.context.view_layer.update(); o.parent=e; o.matrix_parent_inverse=e.matrix_world.inverted()
def pivot(name,loc):
    e=bpy.data.objects.new(name,None); e.location=loc; sc.collection.objects.link(e); bpy.context.view_layer.update(); return e
def poly_prism(name,pts,thick,m,y=0,bevel=0.03):
    me=bpy.data.meshes.new(name); bm=bmesh.new()
    v0=[bm.verts.new((x,y-thick/2,z)) for x,z in pts]; v1=[bm.verts.new((x,y+thick/2,z)) for x,z in pts]
    bm.faces.new(v0[::-1]); bm.faces.new(v1)
    for i in range(len(pts)): j=(i+1)%len(pts); bm.faces.new((v0[i],v0[j],v1[j],v1[i]))
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]); bm.normal_update(); bm.to_mesh(me); bm.free()
    o=bpy.data.objects.new(name,me); sc.collection.objects.link(o)
    b=o.modifiers.new('b','BEVEL'); b.width=bevel; b.segments=2; return finish(o,m,smooth=False)

# engine cowl hump (loft)
cs=[(0.5,3.0,2.7,0.35,2.5),(0.1,3.45,2.7,0.62,2.6),(-0.8,3.82,2.75,0.9,2.8),(-2.0,3.87,2.8,0.95,3),(-3.0,3.7,2.85,0.85,2.8),(-3.8,3.3,2.9,0.5,2.4),(-4.2,3.1,2.95,0.2,2.2)]
cowl=loft(cs,M=40); finish(cowl,OLIVE,sub=2)
# twin engine nacelles + exhausts + intake grilles (left/right)
for sy in (1,-1):
    cyl('nacelle',(-0.7,sy*1.05,3.35),(-3.3,sy*1.05,3.35),0.42,OLIVE,32)
    sph('inlet',(-0.55,sy*1.05,3.35),(0.18,0.42,0.42),DARK,24)
    cyl('exh',(-3.3,sy*1.05,3.35),(-3.9,sy*1.1,3.4),0.3,DARK,24)
    # equipment racks on the sponson sides
    box('rack',(-2.0,sy*1.62,2.55),(2.1,0.5,0.8),OLIVE,bevel=0.08)
    # sponsons + main gear
    box('sponson',(-1.45,sy*1.45,1.2),(1.7,0.6,0.62),OLIVE,bevel=0.18)
    cyl('strut',(-1.45,sy*1.45,1.0),(-1.48,sy*1.62,0.3),0.07,METAL,12)
    cyl('wheel',(-1.48,sy*1.55,0.3),(-1.48,sy*1.78,0.3),0.31,DARK,32)
    cyl('hubcap',(-1.48,sy*1.62,0.3),(-1.48,sy*1.8,0.3),0.14,METAL,16)
    # nose gear twin
    cyl('nstrut',(3.55,sy*0.5,0.8),(3.53,sy*0.55,0.3),0.05,METAL,12)
    cyl('nwheel',(3.53,sy*0.42,0.3),(3.53,sy*0.7,0.3),0.28,DARK,32)
# FLIR ball under nose + searchlight
sph('flir',(4.46,0,0.62),(0.26,0.26,0.26),DARK,32); sph('flirlens',(4.68,0,0.62),(0.1,0.17,0.17),GLASS,16)
box('light',(4.3,0.0,0.82),(0.3,0.4,0.15),WHITE,bevel=0.04)
# antennas
box("ant1",(2.9,0,3.2),(0.5,0.05,0.28),OLIVE,rot=(0,math.radians(-25),0),bevel=0.01)
box('ant2',(-2.8,0,3.7),(0.4,0.04,0.35),OLIVE,rot=(0,math.radians(20),0),bevel=0.01)
# tail: swept fin, stabilizer, tail rotor
poly_prism('fin',[(FX(.82),2.45),(FX(.95),4.5),(FX(1.0),4.6),(FX(.955),2.4),(FX(.88),2.25)],0.14,OLIVE)
poly_prism('stab',[(FX(.805),0),(FX(.85),0),(FX(.85),0),(FX(.805),0)],0.1,OLIVE) if False else None
box('stab',(FX(.83),0,2.4),(0.8,3.5,0.1),OLIVE,bevel=0.03)
box('strobe',(FX(1.0),0,4.62),(0.1,0.1,0.1),RED)
cyl('tgb',(FX(.9),0,2.55),(FX(.96),0,2.7),0.18,METAL,16)
tr=pivot('rotor_tail',(FX(.915),0.4,3.0))
hub=cyl('trhub',(FX(.915),0.34,3.0),(FX(.915),0.5,3.0),0.14,METAL); attach(hub,tr)
for k in range(4):
    a=math.radians(k*90+30)
    bpy.ops.mesh.primitive_cube_add(location=(FX(.915),0.45,3.0)); b=bpy.context.object
    b.scale=(0.12,0.015,0.55); bpy.ops.object.transform_apply(scale=True,location=False)
    b.data.transform(__import__('mathutils').Matrix.Translation((0,0,0.6))); b.rotation_euler=(0,-a,0)
    finish(b,BLADE,smooth=False); attach(b,tr)
# main rotor: 5 blades + hub + mast
cyl('mast',(0,0,3.85),(0,0,4.4),0.18,METAL,20)
mr=pivot('rotor_main',(0,0,4.5))
hub=sph('hub',(0,0,4.5),(0.5,0.5,0.22),METAL,32); attach(hub,mr)
dome=sph('dome',(0,0,4.65),(0.38,0.38,0.2),METAL,24); attach(dome,mr)
for k in range(5):
    a=math.radians(k*72+10)
    bpy.ops.mesh.primitive_cube_add(location=(0,0,4.5)); b=bpy.context.object
    b.scale=(3.2,0.25,0.025); bpy.ops.object.transform_apply(scale=True,location=False)
    b.data.transform(__import__('mathutils').Matrix.Translation((3.9,0,0))); b.rotation_euler=(0,0,a)
    finish(b,BLADE,smooth=False); attach(b,mr)
    bpy.ops.mesh.primitive_cube_add(location=(0,0,4.5)); t=bpy.context.object
    t.scale=(0.3,0.25,0.028); bpy.ops.object.transform_apply(scale=True,location=False)
    t.data.transform(__import__('mathutils').Matrix.Translation((6.8,0,0.002))); t.rotation_euler=(0,0,a); finish(t,RED,smooth=False); attach(t,mr)


def tor(name,loc,R,r,m,rot=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(location=loc,rotation=rot,major_radius=R,minor_radius=r,major_segments=48,minor_segments=12)
    o=bpy.context.object; o.name=name; return finish(o,m)
# engine intake: rim ring, dark throat, louver slats, centre bullet
for sy in (1,-1):
    xi=-0.5
    tor('inletring',(xi,sy*1.05,3.35),0.40,0.045,METAL,rot=(0,math.radians(90),0))
    for k in range(9):
        z=3.35-0.34+k*0.085
        box('louver',(xi-0.02,sy*1.05,z),(0.04,0.78*math.sqrt(max(0.0,1-((z-3.35)/0.4)**2)),0.03),METAL,bevel=0)
    sph('bullet',(xi-0.03,sy*1.05,3.35),(0.08,0.1,0.1),METAL,16)
    cyl('inletlip',(-0.62,sy*1.05,3.35),(-0.5,sy*1.05,3.35),0.43,OLIVE,40)
# rotor head: sleeves, dampers, pitch links, swashplate
hubz=4.5
cyl('mastcollar',(0,0,3.85),(0,0,4.0),0.26,METAL,24)
sw_fixed=tor('swash_fixed',(0,0,4.05),0.36,0.04,METAL)
sw_rot=tor('swash_rot',(0,0,4.18),0.34,0.035,METAL); attach(sw_rot,mr)
cyl('swash_post',(0,0,4.0),(0,0,4.18),0.1,METAL,16)
for k in range(5):
    a=math.radians(k*72+10); ca,sa=math.cos(a),math.sin(a)
    s1=cyl('sleeve',(0.35*ca,0.35*sa,hubz),(1.15*ca,1.15*sa,hubz),0.11,DARK,16); attach(s1,mr)
    s2=cyl('root',(1.0*ca,1.0*sa,hubz),(1.3*ca,1.3*sa,hubz),0.095,METAL,16); attach(s2,mr)
    # pitch link from rotating swashplate up to blade pitch horn
    pl=cyl('plink',(0.34*ca,0.34*sa,4.2),(0.62*ca-0.1*sa,0.62*sa+0.1*ca,hubz+0.02),0.02,METAL,8); attach(pl,mr)
    ph=box('phorn',(0.62*ca-0.1*sa,0.62*sa+0.1*ca,hubz),(0.16,0.04,0.04),METAL,rot=(0,0,a),bevel=0); attach(ph,mr)
    dm=cyl('damper',(0.5*ca,0.5*sa,hubz+0.12),(1.0*ca-0.08*sa,1.0*sa+0.08*ca,hubz+0.1),0.04,DARK,10); attach(dm,mr)
    bb=sph('bearing',(0.75*ca,0.75*sa,hubz),(0.14,0.14,0.14),DARK,12); attach(bb,mr)
# scissor links on fixed side
for sy in (1,-1):
    cyl('scissor',(0.0,sy*0.1,3.9),(0.0,sy*0.34,4.1),0.025,METAL,8)

# ---------- DETAIL: window / door cutters from blueprint ----------
def apply_mods(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
apply_mods(fus)
def cutter(loc,size,rot=(0,0,0),bevel=0.1):
    bpy.ops.mesh.primitive_cube_add(location=loc,rotation=rot); c=bpy.context.object
    c.scale=(size[0]/2,size[1]/2,size[2]/2); bpy.ops.object.transform_apply(scale=True)
    b=c.modifiers.new('b','BEVEL'); b.width=bevel; b.segments=4; b.limit_method='NONE'; bpy.ops.object.modifier_apply(modifier='b'); return c
cuts=[cutter((3.8,0,2.5),(1.7,1.5,0.4),(0,math.radians(44),0),0.14)]   # windshield
glass_defs=[((3.8,0,2.27),(1.5,1.3,0.16),(0,math.radians(44),0))]
for sy in (1,-1):
    # cockpit door window, two cabin windows, rear hatch window
    for (xa,xb,za,zb) in ((2.8,3.4,1.8,2.55),(0.62,1.5,1.9,2.7),(-0.4,0.5,1.9,2.7),(-2.9,-2.2,1.7,2.26)):
        cx,cz=(xa+xb)/2,(za+zb)/2
        cuts.append(cutter((cx,sy*1.25,cz),(xb-xa,0.4,zb-za),bevel=0.12)); glass_defs.append(((cx,sy*1.12,cz),(xb-xa-0.1,0.2,zb-za-0.1),(0,0,0)))
    # cabin door outline grooves, cockpit door grooves
    for x in (1.7,-1.15): cuts.append(cutter((x,sy*1.3,1.75),(0.03,0.2,1.7),bevel=0.005))
    cuts.append(cutter((0.3,sy*1.3,0.95),(3.0,0.2,0.03),bevel=0.005)); cuts.append(cutter((0.3,sy*1.3,2.85),(3.0,0.2,0.03),bevel=0.005))
    cuts.append(cutter((2.75,sy*1.3,1.8),(0.03,0.2,1.4),bevel=0.005))
for c in cuts:
    m=fus.modifiers.new('bool','BOOLEAN'); m.object=c; m.operation='DIFFERENCE'; m.solver='EXACT'
    bpy.ops.object.select_all(action='DESELECT'); fus.select_set(True); bpy.context.view_layer.objects.active=fus
    bpy.ops.object.modifier_apply(modifier=m.name); bpy.data.objects.remove(c,do_unlink=True)
for loc,size,rot in glass_defs: box('glass',loc,size,GLASS,rot=rot,bevel=0.06)
for sy in (1,-1):
    cyl('handle',(-0.3,sy*1.38,1.4),(0.5,sy*1.38,1.4),0.03,METAL,10)
    box('step',(0.5,sy*1.5,0.62),(0.5,0.25,0.05),METAL,bevel=0.01)
# rescue hoist on starboard roof: base plate + boom reaching outboard, cable hangs clear of the hull
box('hoistbase',(1.45,-0.95,2.93),(0.7,0.5,0.1),METAL,bevel=0.02)
cyl('hoistpost',(1.45,-0.95,2.95),(1.45,-1.0,3.35),0.09,METAL,12)
cyl('hoistboom',(1.5,-1.0,3.3),(1.2,-1.85,3.95),0.07,METAL,12)
cyl('hoistram',(1.0,-0.95,2.98),(1.22,-1.75,3.85),0.04,METAL,10)
box('hoistwinch',(1.35,-1.25,3.5),(0.35,0.25,0.25),DARK,bevel=0.04)
cyl('cable',(1.2,-1.85,3.9),(1.2,-1.85,0.85),0.012,DARK,8)
sph('hook',(1.2,-1.85,0.78),(0.07,0.05,0.09),METAL,12)
for sy in (1,-1):
    cyl('pitot',(4.2,sy*0.55,1.55),(5.2,sy*0.6,1.5),0.018,METAL,8)
box('chinwin',(4.3,0,1.05),(0.9,0.8,0.22),GLASS,rot=(0,math.radians(18),0),bevel=0.07)
cyl('flirarm',(4.46,0,0.8),(4.46,0,0.95),0.05,METAL,12)
box('noselight',(5.15,0,1.3),(0.2,0.55,0.08),WHITE,bevel=0.03)

# windshield frame, centre post and wipers (follow the 44-degree glass plane)
from mathutils import Vector as V3
_t=math.radians(44); U=V3((math.cos(_t),0,-math.sin(_t))); NN=V3((math.sin(_t),0,math.cos(_t))); YY=V3((0,1,0)); C0=V3((3.8,0,2.27))
def P(a,b,off=0.1): return C0+U*a+YY*b+NN*off
def bar(p,q,r,m): return cyl('wbar',tuple(p),tuple(q),r,m,10)
for a in (-0.75,0.75): bar(P(a,-0.65),P(a,0.65),0.03,DARK)
for b in (-0.65,0.65): bar(P(-0.75,b),P(0.75,b),0.03,DARK)
bar(P(-0.75,0),P(0.75,0),0.035,DARK)
bar(P(0.1,-0.65),P(0.1,0.65),0.02,DARK)   # mid rail
for sgn in (1,-1):
    piv=P(0.6,sgn*0.38,0.12); tip=piv+(-U*0.85)+(YY*sgn*0.12)+NN*0.0
    cyl('wpivot',tuple(piv),tuple(piv+NN*0.04),0.035,METAL,12)
    bar(piv,tip,0.012,METAL)
    mid=piv+(tip-piv)*0.35
    bar(mid,tip,0.022,DARK)

# ---------- DECALS: rescue crosses, lettering, tail number ----------
def label(txt,loc,rot,size,m,align='CENTER'):
    bpy.ops.object.text_add(location=loc,rotation=rot); t=bpy.context.object; t.data.body=txt
    t.data.size=size; t.data.align_x=align; t.data.align_y='CENTER'; t.data.extrude=0.004; t.data.bevel_depth=0
    bpy.ops.object.convert(target='MESH'); t=bpy.context.object; t.data.materials.append(m)
    bpy.ops.object.shade_flat(); return t
for sy in (1,-1):
    yy=sy*1.292; rz=0 if sy<0 else math.pi
    # cross plate (white square, red cross) on the cabin side, below the windows
    box('cplate',(-1.7,sy*1.2,1.9),(0.8,0.03,0.8),WHITE,bevel=0)
    box('cr1',(-1.7,sy*1.22,1.9),(0.52,0.03,0.15),RED,bevel=0); box('cr2',(-1.7,sy*1.22,1.9),(0.15,0.03,0.52),RED,bevel=0)
    label('RESCUE',(0.9,sy*1.285,1.35),(math.pi/2,0,rz),0.34,WHITE)
    label('12',(3.1,sy*1.16,1.35),(math.pi/2,0,rz),0.34,WHITE)
    label('JA-6465',(-8.55,sy*0.082,3.45),(math.pi/2,0,rz),0.26,WHITE)
# roof number + belly red cross for aerial identification
label('6465',(0.8,0,3.0),(0,0,math.radians(90)),0.55,RED)

# ---------- join all hull parts, UV, shader, BAKE ----------
hull=[o for o in bpy.data.objects if o.type=='MESH' and o.data.materials and o.data.materials[0]==OLIVE]
for o in hull: apply_mods(o) if o.modifiers else None
bpy.ops.object.select_all(action='DESELECT')
for o in hull: o.select_set(True)
bpy.context.view_layer.objects.active=fus; bpy.ops.object.join()
fus.name='hull'
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=0.004); bpy.ops.object.mode_set(mode='OBJECT')
fus.data.materials.clear()
hm=bpy.data.materials.new('hullbake'); hm.use_nodes=True; nt=hm.node_tree; N=nt.nodes; L=nt.links; N.clear()
def nd(t,**k):
    n=N.new(t)
    for a,v in k.items():
        setattr(n,a,v)
    return n
tc=nd('ShaderNodeTexCoord'); sep=nd('ShaderNodeSeparateXYZ'); comb=nd('ShaderNodeCombineXYZ')
L.new(tc.outputs['Object'],sep.inputs[0]); L.new(sep.outputs[0],comb.inputs[0]); L.new(sep.outputs[2],comb.inputs[1])
def sc_(v): 
    n=nd('ShaderNodeMapping'); n.inputs['Scale'].default_value=(v,v,v); L.new(comb.outputs[0],n.inputs[0]); return n
# panel lines
brick=nd('ShaderNodeTexBrick'); brick.inputs['Color1'].default_value=(1,1,1,1); brick.inputs['Color2'].default_value=(1,1,1,1)
brick.inputs['Mortar'].default_value=(0,0,0,1); brick.inputs['Mortar Size'].default_value=0.012; brick.inputs['Bias'].default_value=0
brick.inputs['Brick Width'].default_value=1.4; brick.inputs['Row Height'].default_value=0.9; brick.inputs['Scale'].default_value=0.9
L.new(comb.outputs[0],brick.inputs['Vector'])
# rivets
vor=nd('ShaderNodeTexVoronoi'); vor.feature='DISTANCE_TO_EDGE' if False else 'F1'; vor.inputs['Scale'].default_value=22
L.new(sc_(1.0).outputs[0],vor.inputs['Vector'])
rv=nd('ShaderNodeMapRange'); rv.inputs['From Min'].default_value=0.0; rv.inputs['From Max'].default_value=0.07; rv.inputs['To Min'].default_value=0.0; rv.inputs['To Max'].default_value=1.0; rv.clamp=True
L.new(vor.outputs['Distance'],rv.inputs[0])
# large-scale color mottling
nz=nd('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=3.5; nz.inputs['Detail'].default_value=8; L.new(tc.outputs['Object'],nz.inputs['Vector'])
ramp=nd('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(0.62,0.63,0.62,1); ramp.color_ramp.elements[1].color=(0.82,0.83,0.82,1)
L.new(nz.outputs['Fac'],ramp.inputs[0])
# dirt: ambient occlusion + vertical streaks
ao=nd('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value=0.5; ao.samples=8
streak=nd('ShaderNodeTexNoise'); streak.inputs['Scale'].default_value=9; streak.inputs['Detail'].default_value=4
smap=nd('ShaderNodeMapping'); smap.inputs['Scale'].default_value=(14,14,0.9); L.new(tc.outputs['Object'],smap.inputs[0]); L.new(smap.outputs[0],streak.inputs['Vector'])
sr=nd('ShaderNodeMapRange'); sr.inputs['From Min'].default_value=0.42; sr.inputs['From Max'].default_value=0.7; L.new(streak.outputs['Fac'],sr.inputs[0])
# edge wear via pointiness
geo=nd('ShaderNodeNewGeometry'); bev=nd('ShaderNodeBevel'); bev.inputs['Radius'].default_value=0.035; bev.samples=8
dt=nd('ShaderNodeVectorMath',operation='DOT_PRODUCT'); L.new(bev.outputs[0],dt.inputs[0]); L.new(geo.outputs['Normal'],dt.inputs[1])
er=nd('ShaderNodeMapRange'); er.inputs['From Min'].default_value=0.995; er.inputs['From Max'].default_value=0.93; L.new(dt.outputs['Value'],er.inputs[0])
def mix(a,b,f,name):
    m=nd('ShaderNodeMix',data_type='RGBA'); L.new(f,m.inputs[0]); L.new(a,m.inputs[6]); L.new(b,m.inputs[7]); return m.outputs[2]
def mulc(a,b,name):
    m=nd('ShaderNodeMix',data_type='RGBA',blend_type='MULTIPLY'); m.inputs[0].default_value=1; L.new(a,m.inputs[6]); L.new(b,m.inputs[7]); return m.outputs[2]
def zramp(src,stops,lo,hi):
    mr_=nd('ShaderNodeMapRange'); mr_.clamp=True; mr_.inputs['From Min'].default_value=lo; mr_.inputs['From Max'].default_value=hi
    L.new(src,mr_.inputs[0])
    r=nd('ShaderNodeValToRGB'); e=r.color_ramp.elements; n=lambda p:(p-lo)/(hi-lo)
    e[0].position=n(stops[0][0]); e[0].color=(stops[0][1],)*3+(1,); e[1].position=n(stops[-1][0]); e[1].color=(stops[-1][1],)*3+(1,)
    for p,v in stops[1:-1]: x=e.new(n(p)); x.color=(v,)*3+(1,)
    L.new(mr_.outputs[0],r.inputs[0]); return r.outputs[0]
band=zramp(sep.outputs[2],[(0.0,0),(1.12,0),(1.2,1),(1.5,1),(1.58,0),(5,0)],0,5)
fin_x=zramp(sep.outputs[0],[(-12,1),(-7.5,1),(-7.2,0),(12,0)],-12,12)
tailband=zramp(sep.outputs[2],[(0,0),(2.1,0),(2.2,1),(6,1)],0,6)
finmask=nd('ShaderNodeMath',operation='MULTIPLY'); L.new(fin_x,finmask.inputs[0]); L.new(tailband,finmask.inputs[1])
redm=nd('ShaderNodeMath',operation='MAXIMUM'); L.new(band,redm.inputs[0]); L.new(finmask.outputs[0],redm.inputs[1])
belly=zramp(sep.outputs[2],[(0,1),(0.78,1),(0.95,0),(6,0)],0,6)
redc=nd('ShaderNodeRGB'); redc.outputs[0].default_value=(0.55,0.03,0.03,1)
gry=nd('ShaderNodeRGB'); gry.outputs[0].default_value=(0.12,0.13,0.13,1)
col=mix(ramp.outputs[0],redc.outputs[0],redm.outputs[0],'red')
col=mix(col,gry.outputs[0],belly,'belly')
col=mulc(col,brick.outputs['Color'],'p')
mud=nd('ShaderNodeRGB'); mud.outputs[0].default_value=(0.07,0.055,0.04,1)
col=mix(col,mud.outputs[0],sr.outputs[0],'streak')
# ao darkening
col=mulc(col,ao.outputs['Color'],'ao')
rcol=nd('ShaderNodeRGB'); rcol.outputs[0].default_value=(0.02,0.02,0.02,1)
col=mix(col,rcol.outputs[0],rv.outputs[0] if False else nd('ShaderNodeMath',operation='SUBTRACT').outputs[0],'x') if False else col
metalc=nd('ShaderNodeRGB'); metalc.outputs[0].default_value=(0.45,0.45,0.43,1)
col=mix(col,metalc.outputs[0],er.outputs[0],'wear')
# rivet dots darker via multiply with (0.6+0.4*dist mask)
rm=nd('ShaderNodeMapRange'); rm.inputs['To Min'].default_value=0.55; rm.inputs['To Max'].default_value=1.0; L.new(rv.outputs[0],rm.inputs[0]); rm.inputs['From Min'].default_value=0; rm.inputs['From Max'].default_value=1
rgb=nd('ShaderNodeCombineColor'); [L.new(rm.outputs[0],rgb.inputs[i]) for i in range(3)]
col=mulc(col,rgb.outputs[0],'riv')
# bump: panel lines + rivets
bh=nd('ShaderNodeMath',operation='MULTIPLY'); L.new(brick.outputs['Fac'] if False else brick.outputs['Color'],bh.inputs[0]) if False else None
bsep=nd('ShaderNodeSeparateColor'); L.new(brick.outputs['Color'],bsep.inputs[0])
add=nd('ShaderNodeMath',operation='MULTIPLY'); L.new(bsep.outputs[0],add.inputs[0]); L.new(rm.outputs[0],add.inputs[1])
bump=nd('ShaderNodeBump'); bump.inputs['Strength'].default_value=0.7; bump.inputs['Distance'].default_value=0.02; L.new(add.outputs[0],bump.inputs['Height'])
pb=nd('ShaderNodeBsdfPrincipled'); L.new(col,pb.inputs['Base Color']); L.new(bump.outputs[0],pb.inputs['Normal'])
pb.inputs['Roughness'].default_value=0.55; pb.inputs['Metallic'].default_value=0.0
out=nd('ShaderNodeOutputMaterial'); L.new(pb.outputs[0],out.inputs[0])
fus.data.materials.append(hm)
# bake targets
def bakeimg(name): 
    im=bpy.data.images.new(name,BAKE_RES,BAKE_RES); return im
col_img=bakeimg('hull_color'); nrm_img=bakeimg('hull_normal'); nrm_img.colorspace_settings.name='Non-Color'
tn=N.new('ShaderNodeTexImage'); N.active=tn
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=24; sc.cycles.use_denoising=False
bpy.ops.object.select_all(action='DESELECT'); fus.select_set(True); bpy.context.view_layer.objects.active=fus
tn.image=col_img; sc.render.bake.use_pass_direct=False; sc.render.bake.use_pass_indirect=False; sc.render.bake.use_pass_color=True; sc.render.bake.margin=8
bpy.ops.object.bake(type='DIFFUSE')
tn.image=nrm_img; bpy.ops.object.bake(type='NORMAL')
col_img.filepath_raw=OUT+'_hull_color.png'; col_img.file_format='PNG'; col_img.save()
nrm_img.filepath_raw=OUT+'_hull_normal.png'; nrm_img.file_format='PNG'; nrm_img.save()
# final lightweight material (glTF-friendly)
fm=bpy.data.materials.new('hullfinal'); fm.use_nodes=True; ft=fm.node_tree; fb=ft.nodes['Principled BSDF']
ci=ft.nodes.new('ShaderNodeTexImage'); ci.image=col_img; ni=ft.nodes.new('ShaderNodeTexImage'); ni.image=nrm_img
nm=ft.nodes.new('ShaderNodeNormalMap'); ft.links.new(ni.outputs[0],nm.inputs['Color']); ft.links.new(nm.outputs[0],fb.inputs['Normal'])
ft.links.new(ci.outputs[0],fb.inputs['Base Color']); fb.inputs['Roughness'].default_value=0.55
fus.data.materials.clear(); fus.data.materials.append(fm)

# ---------- ground + light + render ----------
bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,0)); g=bpy.context.object; finish(g,SNOW,smooth=False); g.scale=(1,1,1)
sun=bpy.data.lights.new('sun','SUN'); sun.energy=4.5; sun.angle=math.radians(1.5); sun.color=(1,0.93,0.82)
so=bpy.data.objects.new('sun',sun); sc.collection.objects.link(so); so.rotation_euler=(math.radians(52),math.radians(8),math.radians(-120))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
bg=w.node_tree.nodes['Background']; bg.inputs['Color'].default_value=(0.55,0.68,0.85,1); bg.inputs['Strength'].default_value=0.9
cam=bpy.data.cameras.new('c'); cam.lens=48; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
sc.render.resolution_x=1280; sc.render.resolution_y=720; sc.cycles.samples=48; sc.cycles.use_denoising=True
sc.view_settings.view_transform='AgX'
for name,loc,tgt in (('a',(15,-19,6.0),(-2.0,0,2.3)),('b',(-16,-10,3.5),(-1.0,0,2.6)),('n',(9.5,-5.5,2.4),(3.8,0,2.0)),('s',(0.5,-14,3.0),(-1.5,0,2.2))):
    co.location=loc; co.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=OUT+'_'+name+'.png'; bpy.ops.render.render(write_still=True)
g.hide_render=True; so.hide_viewport=True
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.data.objects:
    if (o.type=='MESH' and o is not g) or o.type=='EMPTY': o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT+'.glb',export_format='GLB',use_selection=True,export_apply=True)
