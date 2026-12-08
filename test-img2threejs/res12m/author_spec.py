"""Authors object-sculpt-spec.json for RES-12M from the starter spec. Units: metres. +X nose, +Y up, +Z starboard."""
import json, copy, math
S = json.load(open('object-sculpt-spec.json'))
EV = ["fq"]   # evidence ref: front-quarter reference
S['viewEvidence'] = [
  {"id":"fq","view":"front-quarter (port-front, shows starboard door side)","imageRegion":{"x":0,"y":0,"width":1,"height":1,"units":"normalized"},"observations":["grey airframe, orange diagonal cheat lines","sliding cabin door on starboard with three windows","rescue hoist boom above door","two engine nacelles with louvred intakes","tricycle wheeled gear, sensor ball under nose"],"confidence":0.8},
  {"id":"rq","view":"rear-quarter","imageRegion":{"x":0,"y":0,"width":1,"height":1,"units":"normalized"},"observations":["twin exhaust pipes","swept tail fin with orange stripe","stabilizer, tail rotor 4 blades","external equipment racks with containers"],"confidence":0.8},
  {"id":"bp","view":"three-view blueprint","imageRegion":{"x":0,"y":0,"width":1,"height":1,"units":"normalized"},"observations":["length 14.85 m","rotor diameter 14.2 m","height 4.45 m","width 3.4 m"],"confidence":0.9}]
S['coordinateFrame']={"front":"nose toward +X; door/hoist/rack side is PORT = -Z","up":"+Y","scaleReference":"metres; overall length 14.85 m, ground at y=0"}
S['silhouette']={"boundingShape":"elongated oval cabin + tapering tail boom, rotor disc above","aspectRatios":["length:height ~ 3.3:1"],"symmetry":"bilateral about the XY plane (hoist/door/rack asymmetric on starboard)","dominantCurves":["nose slopes down to chin","boom tapers upward to swept fin"],"negativeSpaces":["under tail boom","between fuselage and rotor"],"landmarks":["windshield","engine nacelles","hoist boom","fin"]}
S['assumptions']=["Port side inferred as mirror of starboard except door/hoist/rack","Gear wheels sized from blueprint","Interior not modelled"]
S['suitability']='pass'
S['scores']={k:2 for k in S['scores']}
S['preSpecAssessment']['objectClass'].update({"primaryType":"rescue helicopter (fictional RES-12M)","primaryDomain":"object","formLanguage":["geometric","organic-blend"],"structureKind":["assembled-solid","hinged-rotor","articulated-boom"],"motionPotential":["rotor spin","sliding door","hoist lowering"],"materialFamilies":["painted-aluminium","glass","rubber","bare-steel"],"notes":"Hard-surface vehicle; no humanoid."})
S['preSpecAssessment']['complexity'].update({"reasoning":["many assemblies: fuselage, boom, cowl, rotor head, fin, hoist, gear, racks","repetition: blades, windows, rivets, louvres","dozens of identity-defining details (hoist, sensor ball, louvres, stripes)"]})

def col(c1,c2,cls,note): return {"dominantAlbedo":c1,"secondaryAlbedo":c2,"materialClass":cls,"materialClassConfidence":0.65,"evidence":EV,"samplingNotes":note}
def comp(id,name,level,role,prim,desc,parent,pos,dims,mat,rot=(0,0,0),att=None,anim='static',feats=None,topo='assembled-solid',imp=0.6,collider='box',pivot=None,axis=(0,1,0),chan=None,extra_desc=None):
    gd={"topologyIntent":desc,"edgeTreatment":{"type":"rounded","bevelRadius":0.02,"segments":2},"deformationStack":[],"uvStrategy":"generated procedural coordinates","normalStrategy":"vertex normals from generated geometry"}
    if extra_desc: gd.update(extra_desc)
    c={"id":id,"name":name,"level":level,"role":role,"importance":imp,"confidence":0.7,"primitive":prim,"topologyClass":topo,"topologyRationale":"Rigid vehicle part; " + ("continuous lofted skin" if topo=='continuous-sculpt' else "assembled hard-surface solid") + ".",
       "geometryDescriptor":gd,"parent":parent,"attachment":att,
       "dimensions":{"width":dims[0],"height":dims[1],"depth":dims[2],"units":"m","confidence":0.7},
       "transform":{"position":list(pos),"rotation":list(rot),"scale":[1,1,1]},
       "material":mat,"materialLayers":[mat],
       "colorMaterialRecipe":col("rgba(160,166,172,1.0)","rgba(120,126,132,1.0)","painted-metal","Grey airframe paint read from mid-tone panels."),
       "actionProfile":{"animationRole":anim,"pivot":{"mode":"explicit","localPosition":list(pivot or (0,0,0)),"axis":list(axis),"confidence":0.6},
          "transformChannels":chan or {"translate":True,"rotate":True,"scale":False,"bend":False,"twist":False,"detach":False,"visibility":True,"materialState":False},
          "sockets":[],"collider":{"type":collider,"offset":[0,0,0],"scale":[1,1,1],"isTrigger":False,"notes":"coarse proxy"},"constraints":[],
          "destruction":{"breakable":False,"breakImpulse":0.0,"fractureGroup":"","debrisMaterial":"","seamRefs":[],"detachableFragments":[]}},
       "localFeatures":feats or [],"evidenceRefs":EV}
    return c
def att(parent,start,end,kind='butt',embed=0.02): return {"parentId":parent,"parentSocket":parent+"-socket","localStart":list(start),"localEnd":list(end),"contactType":kind,"embedDepth":embed,"gapTolerance":0.01,"evidenceRefs":EV}
def feat(id,desc,level='meso'): return {"id":id,"description":desc,"confidence":0.7,"level":level,"evidence":EV,"placement":"see component","size":"small","orientation":"surface-aligned","materialEffect":"value/roughness change","geometryEffect":"relief or inset","type":"seam line" if 'seam' in id or 'line' in id else "raised ridge"}

# ---- fuselage profile (from blueprint side/top view) ----
def interp(tab,f):
    for (a,va),(b,vb) in zip(tab,tab[1:]):
        if a<=f<=b: return va+(vb-va)*(f-a)/(b-a)
    return tab[-1][1]
TOP=[(0,1.33),(.01,1.5),(.022,1.72),(.04,2.0),(.06,2.33),(.085,2.7),(.11,3.0),(.13,3.16),(.198,3.0),(.273,2.9),(.42,2.9),(.5,2.9),(.56,2.85)]
BOT=[(0,1.2),(.01,1.08),(.022,.95),(.04,.82),(.06,.73),(.085,.69),(.13,.68),(.42,.68),(.5,.78),(.56,.9)]
HW=[(0,0),(.008,.18),(.02,.42),(.04,.74),(.07,.98),(.1,1.1),(.14,1.2),(.2,1.25),(.35,1.27),(.45,1.2),(.5,1.0),(.56,.8)]
FX=lambda f: 4.93-f*14.85
fst=[]
for f in [0,.006,.014,.024,.036,.05,.065,.08,.1,.13,.2,.28,.35,.42,.5,.56]:
    t,b,h=interp(TOP,f),interp(BOT,f),max(interp(HW,f),0.0)
    fst.append({"position":[round(FX(f),3),round((t+b)/2,3),0.0],"rx":round(h,3),"rz":round((t-b)/2,3)})
fst[0]['rx']=0.0; fst[0]['rz']=0.0
BT=[(.56,2.85),(.62,2.75),(.7,2.65),(.8,2.57),(.87,2.57)]; BB=[(.56,0.9),(.62,1.0),(.7,1.3),(.8,1.65),(.87,1.89)]; BW=[(.56,.8),(.62,.55),(.7,.38),(.8,.22),(.87,.17)]
bst=[]
for f in [.54,.58,.62,.68,.74,.8,.87]:
    t,b,h=interp(BT,max(f,.56)),interp(BB,max(f,.56)),interp(BW,max(f,.56))
    bst.append({"position":[round(FX(f),3),round((t+b)/2,3),0.0],"rx":round(h,3),"rz":round((t-b)/2,3)})

C=[]
fus=comp("fuselage","Fuselage (nose + cabin)","macro","body","tapered-sweep","lofted oval fuselage from blueprint profile, rounded nose sloping to chin",None,(0,0,0),(10.1,2.5,2.5),"hullPaint",topo='continuous-sculpt',imp=1.0,extra_desc={"taperedSweep":{"stations":fst,"radialSegments":32}},feats=[feat("fuselage-panel-seams","Panel seam grooves along cabin, door and nose"),feat("nose-lip-line","Fine seam line around the nose cap")])
fus['attachment']=None
C.append(fus)
C.append(comp("tail-boom","Tail boom","macro","boom","tapered-sweep","tapering boom, upswept toward the fin","fuselage",(0,0,0),(5.2,1.0,0.9),"hullPaint",topo='continuous-sculpt',att=att("fuselage",(-4.0,2.1,0),(-4.2,2.1,0),'overlap',0.15),imp=0.8,extra_desc={"taperedSweep":{"stations":bst,"radialSegments":20}},feats=[feat("boom-top-seam","Upper seam line along boom")]))
cowl_sc=[(0.5,3.0,0.3),(0.1,3.45,0.62),(-0.8,3.82,0.9),(-2.0,3.87,0.95),(-3.0,3.7,0.85),(-3.9,3.3,0.5),(-4.3,3.1,0.2)]
cst=[{"position":[x,round((y+2.7)/2,3),0.0],"rx":w,"rz":round((y-2.7)/2,3)} for x,y,w in cowl_sc]
C.append(comp("engine-cowl","Engine cowl hump","macro","cowl","tapered-sweep","raised hump over cabin carrying the two engines and mast","fuselage",(0,0,0),(4.8,1.1,1.9),"hullPaint",topo='continuous-sculpt',att=att("fuselage",(0.5,2.9,0),(-4.3,2.9,0),'overlap',0.08),imp=0.9,extra_desc={"taperedSweep":{"stations":cst,"radialSegments":24}},feats=[feat("cowl-access-panels","Rectangular access panels with rivet rows on cowl")]))
C.append(comp("rotor-head","Main rotor head + mast","macro","rotor-hub","cylinder","mast cylinder + hub disc with 5 sleeves","engine-cowl",(0,4.2,0),(0.9,1.0,0.9),"bareMetal",att=att("engine-cowl",(0,3.85,0),(0,4.5,0),'socket',0.05),anim='rotor-pivot',pivot=(0,0.3,0),axis=(0,1,0),imp=0.85,topo='assembled-solid',feats=[feat("swashplate","Stacked rotating/fixed swashplate rings with pitch links")]))
fin_pts=[[-7.4,2.45],[-9.2,4.55],[-9.9,4.6],[-9.0,2.4],[-8.2,2.25]]
C.append(comp("tail-fin","Swept tail fin","macro","fin","box","thin swept fin, leading edge sweeps back ~55 deg, orange stripe along trailing edge","tail-boom",(-8.6,3.4,0),(2.5,2.3,0.14),"hullPaint",rot=(0,0,0.0),att=att("tail-boom",(-7.6,2.55,0),(-8.6,2.55,0),'butt',0.04),imp=0.8,feats=[feat("fin-orange-stripe","Orange diagonal stripe on the fin")],extra_desc={"deformationStack":[{"type":"taper","axis":"y","factor":0.5,"notes":"fin chord narrows toward the tip; sweep via rotation"}]}))
C.append(comp("rescue-hoist","Rescue hoist assembly","macro","hoist","box","truss boom on a roof base above starboard door, cable and hook","fuselage",(1.6,3.25,1.1),(1.9,1.1,0.35),"bareMetal",rot=(0,0,0.55),att=att("fuselage",(1.5,2.9,1.0),(1.4,3.1,1.1),'bolted',0.03),anim='boom-swing',pivot=(0.9,-0.4,0),axis=(0,1,0),imp=0.8,feats=[feat("hoist-truss","Open truss boom with two parallel tubes and cross members")]))

# ---- meso ----
Z=1.27
def box_m(id,name,role,pos,dims,mat,parent='fuselage',rot=(0,0,0),feats=None,anim='static',imp=0.5,prim='box'): 
    return comp(id,name,'meso',role,prim,name+" ("+role+")",parent,pos,dims,mat,rot=rot,att=att(parent,pos,pos,'inset',0.02),anim=anim,feats=feats,imp=imp)
M=[]
M.append(box_m("windshield","Windshield glass","glass",(3.85,2.3,0),(1.5,0.05,1.45),"glassTint",rot=(0,0,math.radians(-44)),imp=0.8,feats=[feat("windshield-mullion","Centre post and frame bars")]))
M.append(box_m("nose-chin-window","Nose chin window","glass",(4.45,1.1,0),(0.8,0.05,0.7),"glassTint",rot=(0,0,math.radians(-60))))
M.append(box_m("cockpit-door-window-s","Cockpit door window starboard","glass",(3.1,2.15,1.2),(0.75,0.8,0.04),"glassTint"))
M.append(box_m("cockpit-door-window-p","Cockpit door window port","glass",(3.1,2.15,-1.2),(0.75,0.8,0.04),"glassTint"))
M.append(box_m("cabin-window-a","Cabin window A starboard","glass",(1.05,2.3,1.27),(0.85,0.8,0.04),"glassTint"))
M.append(box_m("cabin-window-b","Cabin window B starboard","glass",(0.05,2.3,1.27),(0.85,0.8,0.04),"glassTint"))
M.append(box_m("cabin-hatch-window","Rear hatch window starboard","glass",(-2.5,2.0,1.15),(0.7,0.56,0.04),"glassTint"))
M.append(box_m("sliding-door","Sliding cabin door panel","door",(0.45,1.75,1.285),(2.6,1.7,0.04),"hullPaint",anim='slide',imp=0.8,feats=[feat("door-seam-frame","Raised door outline and rail")]))
M.append(box_m("door-rail","Upper door rail","rail",(0.45,2.85,1.3),(3.4,0.06,0.07),"bareMetal"))
M.append(box_m("intake-louvre-s","Engine intake starboard","intake",(-0.6,3.35,1.05),(0.2,0.8,0.8),"darkMetal",parent='engine-cowl',imp=0.7,feats=[feat("intake-louvres","Nine horizontal louvre slats across the intake")]))
M.append(box_m("intake-louvre-p","Engine intake port","intake",(-0.6,3.35,-1.05),(0.2,0.8,0.8),"darkMetal",parent='engine-cowl',imp=0.7))
M.append(box_m("exhaust-s","Exhaust pipe starboard","exhaust",(-3.9,3.4,0.8),(0.8,0.6,0.6),"burntMetal",parent='engine-cowl',prim='cylinder'))
M.append(box_m("exhaust-p","Exhaust pipe port","exhaust",(-3.9,3.4,-0.8),(0.8,0.6,0.6),"burntMetal",parent='engine-cowl',prim='cylinder'))
M.append(box_m("sensor-ball","Nose sensor ball","sensor",(4.1,0.55,0),(0.55,0.55,0.55),"blackRubber",prim='sphere',imp=0.8))
M.append(box_m("searchlight","Searchlight lamp","light",(4.7,1.0,-0.75),(0.35,0.35,0.35),"bareMetal",prim='cylinder'))
M.append(box_m("rack-star","Starboard equipment rack","rack",(-1.5,1.55,1.75),(1.9,0.9,0.6),"bareMetal",feats=[feat("rack-containers","Two grey lidded cases with latch bars on a tube frame")],imp=0.7))
M.append(box_m("rack-port","Port equipment rack","rack",(-1.5,1.55,-1.75),(1.9,0.9,0.6),"bareMetal"))
M.append(box_m("main-gear-strut-s","Main gear strut starboard","gear",(-1.5,0.9,1.55),(0.12,1.2,0.12),"bareMetal",prim='cylinder'))
M.append(box_m("main-gear-strut-p","Main gear strut port","gear",(-1.5,0.9,-1.55),(0.12,1.2,0.12),"bareMetal",prim='cylinder'))
M.append(box_m("main-wheel-s","Main wheel starboard","wheel",(-1.5,0.33,1.65),(0.66,0.66,0.3),"blackRubber",prim='cylinder',rot=(math.pi/2,0,0)))
M.append(box_m("main-wheel-p","Main wheel port","wheel",(-1.5,0.33,-1.65),(0.66,0.66,0.3),"blackRubber",prim='cylinder',rot=(math.pi/2,0,0)))
M.append(box_m("nose-wheels","Nose twin wheels","wheel",(3.6,0.3,0),(0.6,0.6,0.7),"blackRubber",prim='cylinder',rot=(math.pi/2,0,0)))
M.append(box_m("horizontal-stab","Horizontal stabilizer","stab",(-7.6,2.5,0),(0.8,0.08,3.5),"hullPaint",parent='tail-boom',imp=0.6))
M.append(box_m("tail-rotor-hub","Tail rotor hub","hub",(-8.7,3.0,0.45),(0.28,0.28,0.28),"bareMetal",parent='tail-fin',prim='cylinder',anim='rotor-pivot'))
M.append(box_m("hoist-cable","Hoist cable","cable",(1.2,2.0,1.85),(0.03,3.0,0.03),"blackRubber",parent='rescue-hoist',prim='cylinder'))
M.append(box_m("hoist-hook","Hoist hook","hook",(1.2,0.55,1.85),(0.14,0.18,0.1),"bareMetal",parent='rescue-hoist',prim='sphere'))
M.append(box_m("main-blade","Main rotor blade (template)","blade",(3.9,4.5,0),(6.4,0.05,0.5),"bladeGrey",parent='rotor-head',imp=0.8))
M.append(box_m("tail-blade","Tail rotor blade (template)","blade",(-8.7,3.6,0.45),(0.12,1.0,0.1),"bladeGrey",parent='tail-rotor-hub'))
# micro-detail geometry
def micro(id,name,role,pos,dims,mat,parent='fuselage',prim='box'):
    c=comp(id,name,'micro',role,prim,name,parent,pos,dims,mat,att=att(parent,pos,pos,'inset',0.01)); return c
mi=[("stripe-cabin-band","Orange lower cheat line (cabin)","livery",(0.2,1.2,1.29),(8.0,0.12,0.02),"orangeStripe"),
    ("rivet-row-nose","Rivet row around windshield","fastener",(3.7,2.6,0.0),(1.4,0.02,0.02),"bareMetal"),
    ("door-handle","Door handle","handle",(1.8,1.5,1.3),(0.18,0.03,0.04),"bareMetal"),
    ("wiper-a","Windshield wiper","wiper",(4.1,2.0,0.4),(0.9,0.02,0.03),"blackRubber"),
    ("wiper-b","Windshield wiper 2","wiper",(4.1,2.0,-0.4),(0.9,0.02,0.03),"blackRubber"),
    ("pitot-tube","Pitot tube","probe",(4.4,1.6,0.6),(0.8,0.03,0.03),"bareMetal"),
    ("roof-antenna","Roof antenna blade","antenna",(2.9,3.3,0.0),(0.3,0.3,0.03),"hullPaint"),
    ("rack-latch","Rack case latch","latch",(-1.5,1.9,1.75),(0.2,0.05,0.5),"bareMetal"),
    ("nav-light","Tail strobe","light",(-9.9,4.6,0.0),(0.1,0.1,0.1),"orangeStripe"),
    ("boom-stripe","Orange stripe on tail boom","livery",(-5.5,2.1,0.4),(3.5,0.1,0.02),"orangeStripe")]
for t in mi:
    par='tail-boom' if t[0]=='boom-stripe' else ('tail-fin' if t[0]=='nav-light' else 'fuselage')
    M.append(micro(t[0],t[1],t[2],t[3],t[4],t[5],parent=par))
S['componentTree']=C+M
for c in S['componentTree']:
    if c['primitive'] not in ('tapered-sweep','lathe','extrude','tube'): c['transform'].pop('scale',None)
for c in S['componentTree']:
    if c['id'] in ('main-blade','tail-blade','main-wheel-s','main-wheel-p','nose-wheels','main-gear-strut-s','main-gear-strut-p','horizontal-stab','rack-star','rack-port','tail-rotor-hub'): c['level']='macro'
# reference shows the DOOR/HOIST side with nose to the image-left = PORT side. Right-handed frame (+X nose, +Y up): port = -Z. Mirror all authored Z.
for c in S['componentTree']:
    c['transform']['position'][2]=-c['transform']['position'][2]
    if c.get('attachment'):
        for k in ('localStart','localEnd'): c['attachment'][k][2]=-c['attachment'][k][2]
CLS={"hullPaint":("rgba(163,169,174,1.0)","rgba(142,149,155,1.0)","metal"),"glassTint":("rgba(26,33,40,1.0)","rgba(60,72,84,1.0)","glass"),"blackRubber":("rgba(22,24,26,1.0)","rgba(40,42,44,1.0)","rubber"),"bareMetal":("rgba(139,144,150,1.0)","rgba(170,175,180,1.0)","metal"),"darkMetal":("rgba(52,56,60,1.0)","rgba(80,84,88,1.0)","metal"),"burntMetal":("rgba(90,74,62,1.0)","rgba(60,50,42,1.0)","metal"),"bladeGrey":("rgba(108,114,120,1.0)","rgba(90,96,102,1.0)","metal"),"orangeStripe":("rgba(228,87,46,1.0)","rgba(200,70,35,1.0)","metal")}
for c in S['componentTree']:
    a,b,k=CLS[c['material']]
    c['colorMaterialRecipe'].update({"dominantAlbedo":a,"secondaryAlbedo":b,"materialClass":k})
def mat(id,name,base,rough,metal,over=None,sec=None,wear=0.15,dirt=0.2):
    m=copy.deepcopy(S['materials'][0]); m.update({"id":id,"name":name,"baseColor":base,"color":base})
    m['albedo']={"dominant":base,"secondary":sec or [base],"samplingNotes":"eyeballed from reference render"}
    m['colorVariation']={"palette":[base]+(sec or []),"pattern":"mottled","amplitude":0.08,"heightCorrelation":0.2}
    m['roughness']={"base":rough,"variation":0.1,"map":"independent-procedural-field","localResponse":"lower on worn edges"}
    m['metalness']={"base":metal,"variation":0.05}
    m['wear']={"edgeWear":wear,"scratches":[],"chips":[]}; m['dirt']={"amount":dirt,"cavityBias":0.6,"color":"#2F2A22"}
    m['localOverrides']=over or [{"id":id+"-wear","description":"edge wear and dirt in seams","confidence":0.6}]
    return m
S['materials']=[
 mat("hullPaint","Grey airframe paint","#A3A9AE",0.55,0.1,over=[{"id":"panel-seams","description":"dark panel lines and rivet rows","confidence":0.7},{"id":"oil-streaks","description":"dirt streaks behind panels","confidence":0.5},{"id":"hullPaint-wear","description":"worn paint edges","confidence":0.5}],sec=["#8E959B","#B4BAC0"]),
 mat("glassTint","Tinted glass","#1A2128",0.08,0.2,over=[{"id":"glass-frame","description":"dark rubber frame edge","confidence":0.6}],wear=0.0,dirt=0.05),
 mat("blackRubber","Rubber / black plastic","#16181A",0.8,0.0),
 mat("bareMetal","Bare steel / aluminium","#8B9096",0.35,0.85,wear=0.25),
 mat("darkMetal","Dark louvred metal","#34383C",0.45,0.6),
 mat("burntMetal","Burnt exhaust metal","#5A4A3E",0.5,0.7,wear=0.3,dirt=0.4),
 mat("bladeGrey","Rotor blade finish","#6C7278",0.5,0.2),
 mat("orangeStripe","Orange livery stripe","#E4572E",0.5,0.0)]

def D(id,desc,comp,mat,kind,mapsto,prio='important',zone='zone-r1c1.png'):
    return {"id":id,"description":desc,"priority":prio,"componentRef":comp,"materialRef":mat,"evidenceRef":zone,"confidence":0.7,"realization":"unreported","kind":kind,"mapsTo":{"ref":mapsto}}
S['componentTree'][0]['localFeatures'].append(feat("nose-fairing-bevel","Soft chamfer where nose cap meets cabin"))
S['preSpecAssessment']['detailInventory']['details']=[
 D("windshield-frame","Three-pane windshield with dark frame bars","windshield","glassTint","linework","windshield/windshield-mullion",'critical',"zone-r1c0.png"),
 D("hoist-truss","Open truss hoist boom with parallel tubes","rescue-hoist","bareMetal","seam","rescue-hoist/hoist-truss",'critical',"zone-r0c0.png"),
 D("louvre-intake","Louvred engine intake face","intake-louvre-s","darkMetal","linework","intake-louvre-s/intake-louvres",'critical',"zone-r0c2.png"),
 D("panel-seams","Dark panel seam grooves over fuselage","fuselage","hullPaint","seam","fuselage/fuselage-panel-seams",'critical',"zone-r1c1.png"),
 D("door-outline","Raised sliding door outline with rail","sliding-door","hullPaint","seam","sliding-door/door-seam-frame",'critical',"zone-r1c1.png"),
 D("cowl-panels","Access panels and rivet rows on cowl","engine-cowl","hullPaint","fastener","engine-cowl/cowl-access-panels",'important',"zone-r0c1.png"),
 D("swashplate-stack","Swashplate rings and pitch links","rotor-head","bareMetal","bevel","rotor-head/swashplate",'important',"zone-r0c1.png"),
 D("rack-cases","Grey cases with latch bars on tube rack","rack-star","bareMetal","fastener","rack-star/rack-containers",'important',"zone-r2c2.png"),
 D("fin-stripe","Orange stripe along the fin","tail-fin","orangeStripe","decal","tail-fin/fin-orange-stripe",'important',"zone-r0c2.png"),
 D("boom-seam","Seam line along tail boom top","tail-boom","hullPaint","seam","tail-boom/boom-top-seam",'important',"zone-r1c2.png"),
 D("nose-lip","Seam around nose cap","fuselage","hullPaint","seam","fuselage/nose-lip-line",'important',"zone-r1c0.png"),
 D("nose-bevel","Chamfer around nose cap","fuselage","hullPaint","bevel","fuselage/nose-fairing-bevel",'minor',"zone-r1c0.png"),
 D("paint-dirt","Dirt and oil streaks behind panels","fuselage","hullPaint","stain","hullPaint/oil-streaks",'important',"zone-r1c1.png"),
 D("glass-rubber-frame","Dark rubber seal around glass","windshield","glassTint","seam","glassTint/glass-frame",'minor',"zone-r1c0.png"),
 D("hull-wear","Worn edges on hull paint","fuselage","hullPaint","stain","hullPaint/hullPaint-wear",'minor',"zone-r1c1.png"),
 D("blade-wear","Edge wear on rotor blades","main-blade","bladeGrey","stain","bladeGrey/bladeGrey-wear",'minor',"zone-r0c0.png"),
 D("exhaust-burn","Burn discolouration at exhaust","exhaust-s","burntMetal","stain","burntMetal/burntMetal-wear",'minor',"zone-r0c2.png"),
 D("orange-livery","Orange diagonal cheat lines","stripe-cabin-band","orangeStripe","decal","orangeStripe/orangeStripe-wear",'important',"zone-r2c1.png")]
S['repetitionSystems']=[
 {"id":"mainBladeFan","kind":"radial-array","count":5,"pitch":72,"axis":"+Y","target":"main-blade","realization":"Instance main-blade 5x around the mast at 72 degrees.","evidence":EV,"confidence":0.85,"buildsGeometry":True,"instances":5},
 {"id":"tailBladeCross","kind":"radial-array","count":4,"pitch":90,"axis":"+Z","target":"tail-blade","realization":"Instance tail-blade 4x around the tail rotor hub.","evidence":EV,"confidence":0.8,"buildsGeometry":True,"instances":4},
 {"id":"louvreStack","kind":"linear-array","count":9,"pitch":0.085,"axis":"+Y","target":"intake-louvre-s","realization":"Louvre slats across each intake face.","evidence":EV,"confidence":0.6,"buildsGeometry":True,"instances":9}]
S['featureReviewTargets']=[
 {"id":"overall-silhouette","name":"Overall helicopter silhouette (long boom, big rotor, hump cowl)","tier":"critical","passIds":["blockout"],"minimumScore":0.75,"mustPass":True,"componentRefs":["fuselage","tail-boom","engine-cowl"],"evidenceRefs":EV},
 {"id":"rotor-count","name":"Five-blade main rotor and four-blade tail rotor","tier":"critical","passIds":["structural-pass","form-refinement"],"minimumScore":0.75,"mustPass":True,"componentRefs":["rotor-head","main-blade","tail-blade"],"evidenceRefs":EV},
 {"id":"hoist","name":"Rescue hoist boom, cable and hook","tier":"critical","passIds":["structural-pass","form-refinement"],"minimumScore":0.7,"mustPass":True,"componentRefs":["rescue-hoist","hoist-cable","hoist-hook"],"evidenceRefs":EV},
 {"id":"sliding-door","name":"Sliding cabin door with three windows","tier":"important","passIds":["form-refinement"],"minimumScore":0.7,"mustPass":False,"componentRefs":["sliding-door","cabin-window-a","cabin-window-b"],"evidenceRefs":EV},
 {"id":"sensor-ball","name":"Nose sensor ball and searchlight","tier":"important","passIds":["form-refinement"],"minimumScore":0.7,"mustPass":False,"componentRefs":["sensor-ball","searchlight"],"evidenceRefs":EV}]
S['lightingFromPhoto']=[{"role":"key","direction":"upper-left front, ~40deg elevation","colorTemp":"neutral","intensity":"moderate","evidence":EV},{"role":"fill","direction":"ambient bounce","colorTemp":"neutral","intensity":"low","evidence":EV},{"role":"environment","direction":"soft studio IBL","colorTemp":"neutral","intensity":"low","note":"ACES filmic, exposure ~1.0, soft contact shadow","evidence":EV}]

# children are placed in the PARENT's local frame by the generator: convert authored world positions to parent-local.
for c in S['componentTree']:
    if c['id'] in ('rescue-hoist','tail-fin'): c['transform']['rotation']=[0,0,0]
W={c['id']:list(c['transform']['position']) for c in S['componentTree']}
for c in S['componentTree']:
    p=c.get('parent')
    if p:
        pw=W[p]
        c['transform']['position']=[round(a-b,4) for a,b in zip(W[c['id']],pw)]
        if c.get('attachment'):
            for k in ('localStart','localEnd'): c['attachment'][k]=[round(a-b,4) for a,b in zip(c['attachment'][k],pw)]
json.dump(S,open('object-sculpt-spec.json','w'),indent=1,ensure_ascii=False)
print('components',len(S['componentTree']),'materials',len(S['materials']))
