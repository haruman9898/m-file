# Build the 3D one-mission scene from the time-management mock.
# usage: python3 build.py   (writes dist/)
import base64, os, re, shutil
R = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(R)
D = os.path.join(R, 'dist'); shutil.rmtree(D, ignore_errors=True); os.makedirs(D + '/addons/loaders'); os.makedirs(D + '/addons/utils'); os.makedirs(D + '/assets')
A = P + '/asset-origin-test/'
shutil.copy(A + 'three.module.min.js', D)
for f in ['loaders/GLTFLoader.js', 'utils/BufferGeometryUtils.js', 'utils/SkeletonUtils.js']: shutil.copy(A + 'addons/' + f, D + '/addons/' + f)
SURV = os.environ.get('SURV', '/tmp/claude-0/s/581856396414/scratchpad/handoff/survivor-trellis.glb')
srcs = {'soldier': P + '/models3d/soldier.glb', 'enemy': P + '/models3d/enemy.glb', 'heli': A + 'models/heli_v11_lite.glb', 'hut': A + 'models/hut_trellis.glb', 'survivor': SURV}
for k, p in srcs.items():
    open(f'{D}/assets/{k}.js', 'w').write('export default "' + base64.b64encode(open(p, 'rb').read()).decode() + '"')
html = open(P + '/timemgmt-mock/index.html', encoding='utf-8').read()
js3 = open(R + '/scene3d.js', encoding='utf-8').read()
def rep(a, b, cnt=1):
    global html
    assert html.count(a) == cnt, (html.count(a), a[:70])
    html = html.replace(a, b)
rep('<script>\nconst $=', '<script type="importmap">{"imports":{"three":"./three.module.min.js"}}</script>\n<script type="module">\nimport * as THREE from "three";\nimport {GLTFLoader} from "./addons/loaders/GLTFLoader.js";\nimport * as SkeletonUtils from "./addons/utils/SkeletonUtils.js";\nconst $=')
rep('<title>灯台飛行隊 地上フェーズ：タイムマネジメント モック</title>', '<title>灯台飛行隊 地上フェーズ：3D版（1ミッション試作）</title>')
rep('#cv{position:absolute;', '#gl{position:absolute;inset:0;width:100%;height:100%;display:block;touch-action:none;filter:saturate(.82) contrast(1.08) sepia(.12)}#vig{position:absolute;inset:0;z-index:2;pointer-events:none;background:radial-gradient(ellipse at 50% 46%,rgba(0,0,0,0) 45%,rgba(2,6,4,.62) 100%)}#cv{position:absolute;z-index:1;')
rep('<div id="cvw"><canvas id="cv"></canvas>', '<div id="cvw"><canvas id="gl"></canvas><canvas id="cv"></canvas><div id="vig"></div>')
# --- sim hooks
rep('function memShoot(G,m,c,dt,moving){', 'function memShoot(G,m,c,dt,moving){m.shotT=G.t;m.tgt=c;')
rep('function enemyShoot(G,c,tgt,dt,moving){', 'function enemyShoot(G,c,tgt,dt,moving){c.shotT=G.t;')
# --- projection: tilted orthographic camera
rep('V={sc:(Hh-30)/2/viewR(),cx:W/2,cy:Hh/2-14}}', 'V={sc:(Hh-30)/2/(viewR()*SINE),ky:SINE,cx:W/2,cy:Hh/2-14};camSetup()}')
rep('let W=0,Hh=0,DPR=1,V={sc:1,cx:0,cy:0};', 'let W=0,Hh=0,DPR=1,V={sc:1,ky:1,cx:0,cy:0};')
rep('const P=(x,y)=>({x:V.cx+x*V.sc,y:V.cy+y*V.sc});', 'const P=(x,y)=>({x:V.cx+x*V.sc,y:V.cy+y*V.sc*V.ky});\nconst unP=(sx,sy)=>({x:(sx-V.cx)/V.sc,y:(sy-V.cy)/(V.sc*V.ky)});\nconst eAt=(x,y,r,a0,a1)=>ctx.ellipse(x,y,r,r*V.ky,0,a0,a1);')
# forest bg removed: transparent over 3D
rep("ctx.setTransform(DPR,0,0,DPR,0,0);ctx.fillStyle='#070d14';ctx.fillRect(0,0,W,Hh);if(!G)return;", "ctx.setTransform(DPR,0,0,DPR,0,0);ctx.clearRect(0,0,W,Hh);if(!G)return;")
a = html.index('  // 森の背景'); b = html.index('  // 視界外は暗く')
html = html[:a] + html[b:]
rep("const hole=(x,y,r)=>{const g=f.createRadialGradient(x,y,r*.7,x,y,r);g.addColorStop(0,'rgba(0,0,0,1)');g.addColorStop(1,'rgba(0,0,0,0)');f.fillStyle=g;f.beginPath();f.arc(x,y,r,0,7);f.fill()}", "const hole=(x,y,r)=>{f.save();f.translate(x,y);f.scale(1,V.ky);const g=f.createRadialGradient(0,0,r*.7,0,0,r);g.addColorStop(0,'rgba(0,0,0,1)');g.addColorStop(1,'rgba(0,0,0,0)');f.fillStyle=g;f.beginPath();f.arc(0,0,r,0,7);f.fill();f.restore()}")
rep("f.fillStyle='rgba(3,8,12,.72)'", "f.fillStyle='rgba(3,8,12,.66)'")
rep("ctx.beginPath();ctx.arc(c0.x,c0.y,r*V.sc,0,7);ctx.stroke()}", "ctx.beginPath();eAt(c0.x,c0.y,r*V.sc,0,7);ctx.stroke()}")
rep("ctx.beginPath();ctx.arc(c0.x,c0.y,rr*ph+12,0,7);ctx.stroke();", "ctx.beginPath();eAt(c0.x,c0.y,rr*ph+12,0,7);ctx.stroke();")
rep("ctx.lineCap='butt';ctx.beginPath();ctx.arc(c0.x,c0.y,rr,th0,th1);ctx.stroke()", "ctx.lineCap='butt';ctx.beginPath();eAt(c0.x,c0.y,rr,th0,th1);ctx.stroke()")
rep("ctx.beginPath();ctx.arc(c0.x,c0.y,T.boardR*V.sc,0,7);ctx.stroke();", "ctx.beginPath();eAt(c0.x,c0.y,T.boardR*V.sc,0,7);ctx.stroke();")
rep("ctx.fillText('収容圏',c0.x,c0.y-T.boardR*V.sc-5)", "ctx.fillText('収容圏',c0.x,c0.y-T.boardR*V.sc*V.ky-5)")
rep("ctx.setLineDash([4,5]);ctx.beginPath();ctx.arc(c0.x,c0.y,T.reachR*V.sc,0,7);ctx.stroke();ctx.setLineDash([])}", "ctx.setLineDash([4,5]);ctx.beginPath();eAt(c0.x,c0.y,T.reachR*V.sc,0,7);ctx.stroke();ctx.setLineDash([])}")
# survivor / heli 2D markers -> thin ground marks only (3D models carry the look)
rep("if(!sv.aboard){ctx.fillStyle=sv.treated?'#ffd18c':'#ff9a4d';ctx.beginPath();ctx.ellipse(sp.x,sp.y,8,4,.4,0,7);ctx.fill();\n    ctx.strokeStyle='#ffb35c';ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(sp.x,sp.y,13+Math.sin(t*4)*2,0,7);ctx.stroke();",
    "if(!sv.aboard){ctx.strokeStyle='#ffb35c';ctx.lineWidth=1.5;ctx.beginPath();eAt(sp.x,sp.y,15+Math.sin(t*4)*2,0,7);ctx.stroke();")
rep("ctx.fillText(sv.treated?(sv.carry?'運搬中':'要運搬'):'要処置',sp.x-18,sp.y-18)}", "ctx.fillText(sv.treated?(sv.carry?'運搬中':'要運搬'):'要処置',sp.x-18,sp.y-26)}")
rep("ctx.fillStyle='#2b3b52';ctx.beginPath();ctx.arc(c0.x,c0.y,10,0,7);ctx.fill();ctx.strokeStyle=hc;ctx.lineWidth=2+G.dmg/22;ctx.beginPath();ctx.arc(c0.x,c0.y,10,0,7);ctx.stroke();\n  ctx.fillStyle=hc;ctx.font='bold 11px sans-serif';ctx.fillText('H',c0.x-4,c0.y+4);",
    "ctx.strokeStyle=hc;ctx.globalAlpha=.55;ctx.lineWidth=1.5+G.dmg/40;ctx.beginPath();eAt(c0.x,c0.y,16,0,7);ctx.stroke();ctx.globalAlpha=1;")
rep("const bw=26,bx=c0.x-bw/2,by=c0.y+15,", "const bw=34,bx=c0.x-bw/2,by=c0.y+20,")
# enemies: 3D units + ring/progress only
rep("if(c.type==='squad'){ctx.fillStyle='#ffa53b';for(let i=0;i<c.n;i++){const ox=(i-(c.n-1)/2)*9;ctx.beginPath();ctx.moveTo(p.x+ox,p.y-6);ctx.lineTo(p.x+ox+5,p.y);ctx.lineTo(p.x+ox,p.y+6);ctx.lineTo(p.x+ox-5,p.y);ctx.fill()}}\n    else{ctx.fillStyle=c.reached?'#ff3b30':'#ff6b5f';for(let i=0;i<c.n;i++){const ox=(i-(c.n-1)/2)*8;ctx.beginPath();ctx.moveTo(p.x+ox,p.y-7);ctx.lineTo(p.x+ox+5,p.y+4);ctx.lineTo(p.x+ox-5,p.y+4);ctx.fill()}}\n",
    "{const mk=c.type==='squad'?'#ffa53b':(c.reached?'#ff3b30':'#ff6b5f'),my=p.y-ENH-8;ctx.fillStyle=mk;ctx.beginPath();if(c.type==='squad'){ctx.moveTo(p.x,my-6);ctx.lineTo(p.x+5,my);ctx.lineTo(p.x,my+6);ctx.lineTo(p.x-5,my)}else{ctx.moveTo(p.x,my+5);ctx.lineTo(p.x+6,my-5);ctx.lineTo(p.x-6,my-5)}ctx.fill()}\n")
rep("ring(p,15,f,c.reached?'#ff3b30':f>.85?'#ff5d4f':f>.6?'#f0b94a':'#8497ae',3);\n    if(c.prog>0)ring(p,20,c.prog/c.need,'#5fd38a',3);", "ring(p,15,f,c.reached?'#ff3b30':f>.85?'#ff5d4f':f>.6?'#f0b94a':'#8497ae',3);\n    if(c.prog>0)ring(p,20,c.prog/c.need,'#5fd38a',3);")
rep("if(c.type==='heli'&&!c.reached){ctx.strokeStyle='rgba(255,93,79,.3)'", "if(c.type==='heli'&&!c.reached){ctx.strokeStyle='rgba(255,93,79,.3)'")
# smoke
rep("const p=P(s.x,s.y),f=Math.min(1,s.t/.8+.3),life=1-Math.max(0,(s.t-(s.life-3))/3),r=s.r*V.sc*f;", "const p=P(s.x,s.y),f=Math.min(1,s.t/.8+.3),life=1-Math.max(0,(s.t-(s.life-3))/3),r=s.r*V.sc*f;ctx.save();ctx.translate(p.x,p.y);ctx.scale(1,V.ky);ctx.translate(-p.x,-p.y);")
rep("ctx.strokeStyle=`rgba(200,215,230,${.35*life})`;ctx.setLineDash([3,4]);ctx.lineWidth=1;ctx.beginPath();ctx.arc(p.x,p.y,s.r*V.sc,0,7);ctx.stroke();ctx.setLineDash([])}", "ctx.strokeStyle=`rgba(200,215,230,${.35*life})`;ctx.setLineDash([3,4]);ctx.lineWidth=1;ctx.beginPath();ctx.arc(p.x,p.y,s.r*V.sc,0,7);ctx.stroke();ctx.setLineDash([]);ctx.restore()}")
rep("ctx.beginPath();ctx.arc(p.x,p.y,T.smokeRange*V.sc,0,7);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle='#cfe3f5';ctx.font='bold 11px sans-serif';ctx.fillText('投げる場所をタップ',p.x-40,p.y-T.smokeRange*V.sc-6)", "ctx.beginPath();eAt(p.x,p.y,T.smokeRange*V.sc,0,7);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle='#cfe3f5';ctx.font='bold 11px sans-serif';ctx.fillText('投げる場所をタップ',p.x-40,p.y-T.smokeRange*V.sc*V.ky-6)")
# members: 3D model; 2D ring + hp + icon
rep("const rr=S.sel===m?15+2*Math.sin(performance.now()/160):10;ctx.save();ctx.strokeStyle=m.col;ctx.lineWidth=S.sel===m?4:1.5;ctx.globalAlpha=S.sel===m?1:.7;ctx.beginPath();ctx.arc(p.x,p.y,rr,0,7);ctx.stroke();if(S.sel===m){ctx.strokeStyle='#fff';ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(p.x,p.y,rr+4,0,7);ctx.stroke()}ctx.restore()}",
    "const rr=S.sel===m?17+2*Math.sin(performance.now()/160):12;ctx.save();ctx.strokeStyle=m.col;ctx.lineWidth=S.sel===m?4:1.5;ctx.globalAlpha=S.sel===m?1:.7;ctx.beginPath();eAt(p.x,p.y,rr,0,7);ctx.stroke();if(S.sel===m){ctx.strokeStyle='#fff';ctx.lineWidth=1.5;ctx.beginPath();eAt(p.x,p.y,rr+4,0,7);ctx.stroke()}ctx.restore()}")
rep("ctx.globalAlpha=m.down?.55:1;ctx.fillStyle=m.col;ctx.beginPath();ctx.arc(p.x,p.y,m.down?5:7,0,7);ctx.fill();ctx.globalAlpha=1;\n    ctx.fillStyle='#000';ctx.font='bold 9px sans-serif';ctx.fillText(m.id,p.x-3,p.y+3);",
    "{const ty=p.y-(m.down?10:CHH)-4;ctx.fillStyle=m.col;ctx.beginPath();ctx.arc(p.x,ty,5.5,0,7);ctx.fill();ctx.fillStyle='#000';ctx.font='bold 8px sans-serif';ctx.fillText(m.id,p.x-2.7,ty+3)}")
rep("ctx.fillStyle='#0008';ctx.fillRect(p.x-8,p.y+10,16,3.5);const hf=clamp(m.hp/2,0,1);ctx.fillStyle=hf>.6?'#5fd38a':hf>.3?'#f0b94a':'#ff5d4f';ctx.fillRect(p.x-8,p.y+10,16*hf,3.5);", "ctx.fillStyle='#0008';ctx.fillRect(p.x-8,p.y+7,16,3.5);const hf=clamp(m.hp/2,0,1);ctx.fillStyle=hf>.6?'#5fd38a':hf>.3?'#f0b94a':'#ff5d4f';ctx.fillRect(p.x-8,p.y+7,16*hf,3.5);")
rep("ctx.arc(p.x,p.y-22,10,0,7);ctx.fill();const im=iconImg(k,'#ffffff');if(im.complete)ctx.drawImage(im,p.x-7,p.y-29,14,14);", "ctx.arc(p.x,p.y-CHH-22,10,0,7);ctx.fill();const im=iconImg(k,'#ffffff');if(im.complete)ctx.drawImage(im,p.x-7,p.y-CHH-29,14,14);")
rep("ctx.beginPath();ctx.arc(p.x,p.y,T.visM*V.sc,0,7);ctx.stroke();ctx.restore()}\n    if(m.task&&m.task.k==='move'", "ctx.beginPath();eAt(p.x,p.y,T.visM*V.sc,0,7);ctx.stroke();ctx.restore()}\n    if(m.task&&m.task.k==='move'")
rep("ctx.globalAlpha=.25;ctx.setLineDash([4,5]);ctx.beginPath();ctx.arc(q.x,q.y,T.visM*V.sc,0,7);ctx.stroke();ctx.restore()}}", "ctx.globalAlpha=.25;ctx.setLineDash([4,5]);ctx.beginPath();eAt(q.x,q.y,T.visM*V.sc,0,7);ctx.stroke();ctx.restore()}}")
rep("const hl=(x,y,r)=>{const q=P(x,y);ctx.beginPath();ctx.arc(q.x,q.y,r,0,7);ctx.stroke()};", "const hl=(x,y,r)=>{const q=P(x,y);ctx.beginPath();eAt(q.x,q.y,r,0,7);ctx.stroke()};")
# tracers: start/end a little above ground
rep("const a=P(tr.x1,tr.y1),b=P(tr.x2,tr.y2);", "const a=P(tr.x1,tr.y1),b=P(tr.x2,tr.y2);a.y-=CHH*.55;b.y-=ENH*.5;")
# input: world coords from screen
rep("throwSmoke(S.sel,(x-V.cx)/V.sc,(y-V.cy)/V.sc)", "{const w=unP(x,y);throwSmoke(S.sel,w.x,w.y)}")
rep("let wx=(x-V.cx)/V.sc,wy=(y-V.cy)/V.sc;", "const w0=unP(x,y);let wx=w0.x,wy=w0.y;")
# pick radius: tap point should be the model's body (shift up)
rep("const test=(o,tp,rad)=>{const p=P(o.x,o.y),d=Math.hypot(p.x-x,p.y-y);", "const test=(o,tp,rad)=>{const p=P(o.x,o.y),d=Math.hypot(p.x-x,p.y-ENH*.45-y);")
rep("const p=P(m.x,m.y),d=Math.hypot(p.x-x,p.y-y);if(d<bd){bd=d;bm=m}", "const p=P(m.x,m.y),d=Math.hypot(p.x-x,p.y-CHH*.45-y);if(d<bd){bd=d;bm=m}")
rep("draw(now/1000);requestAnimationFrame(frame)}", "sync3d(now/1000,dt);draw(now/1000);requestAnimationFrame(frame)}")
rep("window.MOCK={S,T,throwSmoke,newGame,step,assign,alive,H,pickTarget};\nresize();title();requestAnimationFrame(frame);", "window.MOCK={S,T,throwSmoke,newGame,step,assign,alive,H,pickTarget,P,V};\nwindow.__3d={scene:()=>scene,THREE};\nresize();title();requestAnimationFrame(frame);")
rep("function start(){", "function start(){if(!ASSETS_READY){toast('モデル読み込み中…','w');return}")
rep("$('#go').onclick=start}", "$('#go').onclick=start;loadAssets(p=>{const b=$('#go');if(b)b.textContent=p<1?'モデル読み込み中 '+Math.round(p*100)+'%':'開始'})}")
rep('<h1>地上フェーズ：タイムマネジメント</h1>', '<h1>地上フェーズ：3D版（1ミッション試作）</h1>')

# --- close-up camera mode (3 zoom levels, camera follows squad in close mode)
rep("const viewR=()=>S.zoom?T.viewFar:T.view;","const viewR=()=>[T.view,T.viewFar,T.viewClose][S.zoom|0];")
rep("$('#bZoom').onclick=()=>{S.zoom=!S.zoom;$('#bZoom').textContent=S.zoom?'近景':'広域';resize()};","const ZN=['広域','接写','近景'];$('#bZoom').textContent=ZN[0];$('#bZoom').onclick=()=>{S.zoom=((S.zoom|0)+1)%3;$('#bZoom').textContent=ZN[S.zoom];resize()};")
rep("viewFar:85,","viewFar:85,viewClose:26,")
rep("V={sc:(Hh-30)/2/(viewR()*SINE),ky:SINE,cx:W/2,cy:Hh/2-14};camSetup()}","V={sc:(Hh-30)/2/(viewR()*SINE),ky:SINE,cx:W/2,cy:Hh/2-14,ox:V.ox||0,oy:V.oy||0};camSetup()}")
rep("V={sc:1,ky:1,cx:0,cy:0};","V={sc:1,ky:1,cx:0,cy:0,ox:0,oy:0};")
rep("const P=(x,y)=>({x:V.cx+x*V.sc,y:V.cy+y*V.sc*V.ky});","const P=(x,y)=>({x:V.cx+(x-V.ox)*V.sc,y:V.cy+(y-V.oy)*V.sc*V.ky});")
rep("const unP=(sx,sy)=>({x:(sx-V.cx)/V.sc,y:(sy-V.cy)/(V.sc*V.ky)});","const unP=(sx,sy)=>({x:(sx-V.cx)/V.sc+V.ox,y:(sy-V.cy)/(V.sc*V.ky)+V.oy});")
rep("sync3d(now/1000,dt);","camFollow(dt);sync3d(now/1000,dt);")
# insert 3D layer before UI section
rep('/* ================= UI ================= */', js3 + '\n/* ================= UI ================= */')
open(D + '/index.html', 'w', encoding='utf-8').write(html)
print('ok', len(html), sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(D) for f in fs) // 1024, 'KB')
