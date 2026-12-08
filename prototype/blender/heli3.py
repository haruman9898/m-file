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


# ---------- DETAIL: windows cut into hull, inset glass, panel lines ----------
def apply_mods(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
# remove old flat glass slabs
for o in list(bpy.data.objects):
    if o.name.startswith(('wind','cwin','cabwin')): bpy.data.objects.remove(o,do_unlink=True)
apply_mods(fus)
def cutter(loc,size,rot=(0,0,0),bevel=0.12):
    bpy.ops.mesh.primitive_cube_add(location=loc,rotation=rot); c=bpy.context.object
    c.scale=(size[0]/2,size[1]/2,size[2]/2); bpy.ops.object.transform_apply(scale=True)
    b=c.modifiers.new('b','BEVEL'); b.width=bevel; b.segments=4; b.limit_method='NONE'; bpy.ops.object.modifier_apply(modifier='b'); return c
cuts=[]; glass=[]
cuts.append(cutter((4.55,0,2.72),(1.3,1.9,0.5),(0,math.radians(-30),0),0.14))
for sy in (1,-1):
    cuts.append(cutter((3.9,sy*1.1,2.62),(1.3,0.5,0.62)))
    cuts.append(cutter((1.5,sy*1.25,2.6),(1.2,0.4,0.58)))
    cuts.append(cutter((-0.2,sy*1.25,2.6),(1.2,0.4,0.58)))
    # sliding door seam + hatch panels (shallow grooves)
    for x in (2.55,-1.0):
        cuts.append(cutter((x,sy*1.3,1.9),(0.03,0.2,1.7),bevel=0.005))
    cuts.append(cutter((0.8,sy*1.3,1.15),(3.7,0.2,0.03),bevel=0.005))
    cuts.append(cutter((0.8,sy*1.3,3.0),(3.7,0.2,0.03),bevel=0.005))
for c in cuts:
    m=fus.modifiers.new('bool','BOOLEAN'); m.object=c; m.operation='DIFFERENCE'; m.solver='EXACT'
    bpy.ops.object.select_all(action='DESELECT'); fus.select_set(True); bpy.context.view_layer.objects.active=fus
    bpy.ops.object.modifier_apply(modifier=m.name); bpy.data.objects.remove(c,do_unlink=True)
# glass panes inset behind windows (slightly smaller than the cutters, deeper)
gl=[((4.62,0,2.66),(1.2,1.7,0.4),(0,math.radians(-30),0))]
for sy in (1,-1):
    gl+= [((3.9,sy*1.0,2.62),(1.2,0.3,0.5),(0,0,0)),((1.5,sy*1.15,2.6),(1.1,0.2,0.48),(0,0,0)),((-0.2,sy*1.15,2.6),(1.1,0.2,0.48),(0,0,0))]
for loc,size,rot in gl: box('glass',loc,size,GLASS,rot=rot,bevel=0.06)
# window frames/wipers + door handles + rivet strips are baked via texture; add step & grab handles
for sy in (1,-1):
    cyl('handle',(0.4,sy*1.38,1.5),(1.2,sy*1.38,1.5),0.03,METAL,10)
    box('step',(0.6,sy*1.45,0.95),(0.5,0.25,0.05),METAL,bevel=0.01)
    box('mirror',(5.0,sy*0.95,2.2),(0.1,0.08,0.18),DARK,bevel=0.01)
cyl('wiper',(5.1,0.5,2.35),(5.0,-0.1,2.9),0.015,DARK,8)
# rescue hoist on the right side
box('hoistarm',(0.9,-1.6,3.1),(0.5,0.45,0.35),METAL,bevel=0.03)
cyl('hoistcable',(0.9,-1.85,3.0),(0.9,-1.85,1.9),0.015,DARK,8)
sph('hook',(0.9,-1.85,1.85),(0.07,0.05,0.09),METAL,12)
box('light',(5.35,0,0.95),(0.25,0.35,0.2),WHITE,bevel=0.04)


# ---------- rotors as separate pivots (rotor_main / rotor_tail) ----------
def pivot(name,loc,members):
    e=bpy.data.objects.new(name,None); e.location=loc; sc.collection.objects.link(e); bpy.context.view_layer.update()
    for o in members:
        o.parent=e; o.matrix_parent_inverse=e.matrix_world.inverted()
    return e
main=[o for o in bpy.data.objects if o.type=='MESH' and (o.name=='hub' or (o.data.materials and o.data.materials[0] in (BLADE,RED) and 4.8<sum((o.matrix_world@Vector(c)).z for c in o.bound_box)/8<4.9))]
tail=[o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith(('trb','trhub'))]
print('PIVOT main',len(main),'tail',len(tail),[(o.name,round(o.location.z,2)) for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('Cube')])
pivot('rotor_main',(-0.2,0,4.85),main); pivot('rotor_tail',(-7.55,0.3,3.7),tail)
hull=[o for o in bpy.data.objects if o.type=='MESH' and o.data.materials and o.data.materials[0]==OLIVE]
print('HULL',[o.name for o in hull])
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
ramp=nd('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(0.11,0.125,0.115,1); ramp.color_ramp.elements[1].color=(0.2,0.22,0.2,1)
L.new(nz.outputs['Fac'],ramp.inputs[0])
# dirt: ambient occlusion + vertical streaks
ao=nd('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value=0.5; ao.samples=8
streak=nd('ShaderNodeTexNoise'); streak.inputs['Scale'].default_value=9; streak.inputs['Detail'].default_value=4
smap=nd('ShaderNodeMapping'); smap.inputs['Scale'].default_value=(14,14,0.9); L.new(tc.outputs['Object'],smap.inputs[0]); L.new(smap.outputs[0],streak.inputs['Vector'])
sr=nd('ShaderNodeMapRange'); sr.inputs['From Min'].default_value=0.42; sr.inputs['From Max'].default_value=0.7; L.new(streak.outputs['Fac'],sr.inputs[0])
# edge wear via pointiness
geo=nd('ShaderNodeNewGeometry'); er=nd('ShaderNodeMapRange'); er.inputs['From Min'].default_value=0.52; er.inputs['From Max'].default_value=0.62; L.new(geo.outputs['Pointiness'],er.inputs[0])
def mix(a,b,f,name):
    m=nd('ShaderNodeMix',data_type='RGBA'); L.new(f,m.inputs[0]); L.new(a,m.inputs[6]); L.new(b,m.inputs[7]); return m.outputs[2]
def mulc(a,b,name):
    m=nd('ShaderNodeMix',data_type='RGBA',blend_type='MULTIPLY'); m.inputs[0].default_value=1; L.new(a,m.inputs[6]); L.new(b,m.inputs[7]); return m.outputs[2]
col=ramp.outputs[0]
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
bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,0)); g=bpy.context.object; finish(g,SNOW,smooth=False)
sun=bpy.data.lights.new('sun','SUN'); sun.energy=4.5; sun.angle=math.radians(1.5); sun.color=(1,0.93,0.82)
so=bpy.data.objects.new('sun',sun); sc.collection.objects.link(so); so.rotation_euler=(math.radians(52),math.radians(8),math.radians(-120))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
bg=w.node_tree.nodes['Background']; bg.inputs['Color'].default_value=(0.55,0.68,0.85,1); bg.inputs['Strength'].default_value=0.9
cam=bpy.data.cameras.new('c'); cam.lens=48; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
sc.render.resolution_x=1280; sc.render.resolution_y=720; sc.cycles.samples=48; sc.cycles.use_denoising=True
sc.view_settings.view_transform='AgX'
for name,loc,tgt in (('a',(14,-17,6.5),(-0.8,0,2.5)),('b',(-12,-9,3.2),(0.5,0,2.6))):
    co.location=loc; co.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=OUT+'_'+name+'.png'; bpy.ops.render.render(write_still=True)
g.hide_render=True; so.hide_viewport=True
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.data.objects:
    if (o.type=='MESH' and o is not g) or o.type=='EMPTY': o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT+'.glb',export_format='GLB',use_selection=True,export_apply=True)
