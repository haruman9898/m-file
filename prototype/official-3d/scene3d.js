/* ================= 3D レイヤー（Three.js） =================
   シミュレーションはモックと同一。描画だけ 3D（傾けた正投影カメラ）にして、2D は上に重ねる補助表示。 */
const ELEV=46*Math.PI/180,SINE=Math.sin(ELEV),COSE=Math.cos(ELEV);
const CS=8,HS=26;           // 人物の拡大率（ゲーム縮尺）／ヘリの全長[m]
let CHH=30,ENH=30,ASSETS_READY=false;
const gl=$('#gl');
const renderer=new THREE.WebGLRenderer({canvas:gl,antialias:true,powerPreference:'high-performance'});
renderer.setClearColor(0x050a0f);
const scene=new THREE.Scene();
const cam=new THREE.OrthographicCamera(-1,1,1,-1,1,900);
function camSetup(){
  renderer.setPixelRatio(Math.min(devicePixelRatio||1,2));renderer.setSize(W,Hh,false);
  const sc=V.sc;cam.left=-W/2/sc;cam.right=W/2/sc;cam.top=V.cy/sc;cam.bottom=-(Hh-V.cy)/sc;
  const D=400;cam.position.set(0,D*SINE,D*COSE);cam.lookAt(0,0,0);cam.updateProjectionMatrix();
  CHH=1.8*CS*sc*COSE;ENH=CHH}
scene.add(new THREE.HemisphereLight(0xc4d6ff,0x2b3a22,1.5));
const sun=new THREE.DirectionalLight(0xfff0d2,2.2);sun.position.set(-70,130,50);scene.add(sun);
// 地面
{const c=document.createElement('canvas');c.width=c.height=256;const g=c.getContext('2d');g.fillStyle='#1d3a22';g.fillRect(0,0,256,256);
 const R=rng(5);for(let i=0;i<2600;i++){const t=R();g.fillStyle=`rgba(${20+t*40|0},${55+t*60|0},${25+t*30|0},${.25+R()*.4})`;g.fillRect(R()*256,R()*256,1+R()*3,1+R()*3)}
 const tx=new THREE.CanvasTexture(c);tx.wrapS=tx.wrapT=THREE.RepeatWrapping;tx.repeat.set(30,30);tx.colorSpace=THREE.SRGBColorSpace;tx.anisotropy=4;
 const ground=new THREE.Mesh(new THREE.PlaneGeometry(900,900).rotateX(-Math.PI/2),new THREE.MeshStandardMaterial({map:tx,roughness:1}));scene.add(ground);
 const cl=document.createElement('canvas');cl.width=cl.height=128;const q=cl.getContext('2d'),gr=q.createRadialGradient(64,64,10,64,64,64);gr.addColorStop(0,'rgba(120,100,70,.85)');gr.addColorStop(.7,'rgba(95,85,55,.6)');gr.addColorStop(1,'rgba(95,85,55,0)');q.fillStyle=gr;q.fillRect(0,0,128,128);
 const clear=new THREE.Mesh(new THREE.PlaneGeometry(60,60).rotateX(-Math.PI/2),new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(cl),transparent:true,depthWrite:false}));clear.position.y=.05;scene.add(clear)}
// 木
const TREES=(()=>{const R=rng(321),N=420,pos=[];for(let i=0;i<N;i++){const x=(R()*2-1)*190,z=(R()*2-1)*125;if(Math.hypot(x/1.5,z)<62)continue;pos.push({x,z,s:.7+R()*.8,t:R()})}
 const cone=new THREE.InstancedMesh(new THREE.ConeGeometry(3,10,7).translate(0,8,0),new THREE.MeshStandardMaterial({color:0xffffff,roughness:1,flatShading:true}),pos.length);
 const trunk=new THREE.InstancedMesh(new THREE.CylinderGeometry(.5,.7,3,5).translate(0,1.5,0),new THREE.MeshStandardMaterial({color:0x3a2a1c,roughness:1}),pos.length);
 scene.add(cone,trunk);return{pos,cone,trunk}})();
function placeTrees(sv){const {pos,cone,trunk}=TREES,m=new THREE.Matrix4(),col=new THREE.Color();let n=0;
 for(const p of pos){if(sv&&Math.hypot(p.x-sv.x,p.z-sv.y)<12)continue;m.compose(new THREE.Vector3(p.x,0,p.z),new THREE.Quaternion(),new THREE.Vector3(p.s*.8,p.s*(.55+p.t*.35),p.s*.8));cone.setMatrixAt(n,m);trunk.setMatrixAt(n,m);col.setRGB(.1+p.t*.1,.32+p.t*.18,.16+p.t*.08);cone.setColorAt(n,col);n++}
 cone.count=trunk.count=n;cone.instanceMatrix.needsUpdate=trunk.instanceMatrix.needsUpdate=true;if(cone.instanceColor)cone.instanceColor.needsUpdate=true}
placeTrees(null);
// ブロブ影
const shTex=(()=>{const c=document.createElement('canvas');c.width=c.height=64;const g=c.getContext('2d'),r=g.createRadialGradient(32,32,2,32,32,32);r.addColorStop(0,'rgba(0,0,0,.55)');r.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=r;g.fillRect(0,0,64,64);return new THREE.CanvasTexture(c)})();
const shGeo=new THREE.PlaneGeometry(1,1).rotateX(-Math.PI/2),shMat=new THREE.MeshBasicMaterial({map:shTex,transparent:true,depthWrite:false});
const mkShadow=r=>{const m=new THREE.Mesh(shGeo,shMat);m.scale.set(r*2,1,r*2);m.position.y=.08;return m};

/* ---- アセット ---- */
const AS={};
function b64buf(s){const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return u.buffer}
function loadAssets(cb){
  if(ASSETS_READY){cb(1);return}
  if(loadAssets.p){loadAssets.cbs.push(cb);return}
  loadAssets.p=1;loadAssets.cbs=[cb];const names=['heli','hut','survivor','soldier','enemy'];let done=0;const L=new GLTFLoader();
  const tick=()=>{loadAssets.cbs.forEach(f=>f(done/names.length))};
  Promise.all(names.map(async n=>{const m=await import('./assets/'+n+'.js');
    const g=await new Promise((ok,ng)=>L.parse(b64buf(m.default),'',ok,ng));AS[n]=g;
    if(g.animations)for(const c of g.animations){c.tracks.forEach(t=>{if(t.name==='hips.position'){const v=t.values;const x0=v[0],z0=v[2];for(let i=0;i<v.length;i+=3){v[i]=x0;v[i+2]=z0}}})}
    done++;tick()})).then(()=>{ASSETS_READY=true;buildStatic();tick()}).catch(e=>{console.error(e);toast('モデル読み込み失敗: '+e,'r')})}
const fixMat=o=>o.traverse(q=>{if(q.isMesh){const ms=Array.isArray(q.material)?q.material:[q.material];ms.forEach(m=>{if(m.metalness!=null&&!/glass/i.test(m.name||'')){m.metalness=Math.min(m.metalness,.3);m.roughness=Math.max(m.roughness,.7)}})}});
const fit=(o,len,axis='x')=>{fixMat(o);const b=new THREE.Box3().setFromObject(o),s=b.getSize(new THREE.Vector3());const k=len/s[axis];o.scale.multiplyScalar(k);b.setFromObject(o);o.position.y-=b.min.y;return o};
let heliObj=null,hutObj=null,rotors=[],survObj=null;
function buildStatic(){
  const h=AS.heli.scene.clone(true);fit(h,HS);const hg=new THREE.Group();hg.add(h);h.rotation.y=Math.PI/2;
  const b0=new THREE.Box3().setFromObject(hg);hg.children[0].position.y-=b0.min.y;
  heliObj=hg;scene.add(hg);hg.add(mkShadow(14));
  h.traverse(o=>{if(/rotor_main|rotor_tail/.test(o.name))rotors.push(o)});
  const hut=AS.hut.scene.clone(true);hutObj=new THREE.Group();hutObj.add(hut);fit(hut,11,'x');scene.add(hutObj);
  const sv=AS.survivor.scene.clone(true);sv.traverse(q=>{if(q.isMesh){const ms=Array.isArray(q.material)?q.material:[q.material];ms.forEach(m=>{if(m.emissive)m.emissive.setRGB(.12,.07,.03)})}});fit(sv,1.8*CS*.95,'y');survObj=new THREE.Group();survObj.add(sv);sv.rotation.x=-Math.PI/2;
  const bb=new THREE.Box3().setFromObject(survObj);sv.position.y+=-bb.min.y+.1;scene.add(survObj);survObj.add(mkShadow(4));survObj.visible=false;hutObj.visible=false}

/* ---- キャラクター ---- */
function mkChar(src,scale,tint){
  const root=new THREE.Group(),obj=SkeletonUtils.clone(src.scene);obj.scale.setScalar(scale);root.add(obj);
  obj.traverse(o=>{if(o.isMesh||o.isSkinnedMesh){o.frustumCulled=false;const ms=Array.isArray(o.material)?o.material:[o.material];ms.forEach(m=>{if(m.metalness!=null){m.metalness=0;m.roughness=.85;if(m.color)m.color.multiplyScalar(1.25)}})}});
  root.add(mkShadow(scale*.5));
  const mixer=new THREE.AnimationMixer(obj),acts={};
  for(const c of src.animations){const a=mixer.clipAction(c);acts[c.name]=a;if(/death|getup|hit|throw/.test(c.name)){a.setLoop(THREE.LoopOnce,1);a.clampWhenFinished=true}}
  let gun=null;obj.traverse(o=>{if(o.isBone&&o.name==='gun')gun=o});
  let flash=null;if(gun){flash=new THREE.Mesh(new THREE.SphereGeometry(.14,6,5),new THREE.MeshBasicMaterial({color:0xffd27a}));flash.position.set(0,0,.72);flash.visible=false;gun.add(flash)}
  return{root,obj,mixer,acts,cur:null,flash,yaw:0,v:0,px:null,pz:null,lock:0,scale}}
function play(ch,name,fade=.18,ts=1){if(ch.cur===name){return}
  const n=ch.acts[name];if(!n)return;const o=ch.cur?ch.acts[ch.cur]:null;n.reset();n.setEffectiveTimeScale(ts);n.setEffectiveWeight(1);n.fadeIn(fade).play();if(o)o.fadeOut(fade);ch.cur=name}
const angLerp=(a,b,k)=>{let d=((b-a+Math.PI*3)%(Math.PI*2))-Math.PI;return a+d*Math.min(1,k)};
function faceTo(ch,dx,dz,dt,rate=10){if(Math.hypot(dx,dz)<.01)return;ch.yaw=angLerp(ch.yaw,Math.atan2(dx,dz),dt*rate);ch.root.rotation.y=ch.yaw}
function velOf(ch,x,z,dt){if(ch.px==null){ch.px=x;ch.pz=z}const vx=(x-ch.px)/Math.max(dt,.001),vz=(z-ch.pz)/Math.max(dt,.001);ch.px=x;ch.pz=z;const sp=Math.hypot(vx,vz);ch.v+=(sp-ch.v)*Math.min(1,dt*10);return{vx,vz}}

const C3={G:null,mem:[],en:new Map(),ghosts:[]};
function reset3d(G){for(const ch of C3.mem)scene.remove(ch.root);for(const e of C3.en.values())e.ch.forEach(c=>scene.remove(c.root));for(const g of C3.ghosts)scene.remove(g.root);
  C3.mem=[];C3.en.clear();C3.ghosts=[];C3.G=G;if(!G||!ASSETS_READY)return;
  placeTrees(G.surv);hutObj.visible=true;hutObj.position.set(G.surv.x*.75-15,0,G.surv.y*.75-12);survObj.visible=true;
  for(const m of G.mem){const ch=mkChar(AS.soldier,CS);ch.prevDown=false;ch.hitSeen=-9;ch.smSeen=-9;scene.add(ch.root);play(ch,'idle',0);C3.mem.push(ch)}}
const EOFF=[[0,0],[-5,3],[5,-3],[-3,-5]];
function sync3d(t,dt){
  const G=S.G;if(!ASSETS_READY){renderer.render(scene,cam);return}
  if(G!==C3.G)reset3d(G);
  if(heliObj){for(const r of rotors)r.rotation.y+=dt*(S.phase==='play'?26:8);
    const sh=G&&G.heliHitT!=null&&G.t-G.heliHitT<.3?(Math.random()-.5)*.8:0;heliObj.position.set(sh,0,sh*.5)}
  if(!G){survObj.visible=false;renderer.render(scene,cam);return}
  const live=!G.paused&&!G.over;const ts=live?dt:0;
  // 要救助者
  {const sv=G.surv;survObj.visible=!sv.aboard;survObj.position.set(sv.x,0,sv.y);
    survObj.rotation.y=sv.carry&&sv.treated?0:0}
  // 隊員
  G.mem.forEach((m,i)=>{const ch=C3.mem[i];if(!ch)return;ch.root.visible=true;
    const {vx,vz}=velOf(ch,m.x,m.y,dt||.016);ch.root.position.set(m.x,0,m.y);
    const shooting=G.t-(m.shotT??-9)<.22,moving=ch.v>.8&&!m.down&&!m.dead,carrying=G.surv.carry&&G.surv.treated&&m.task&&m.task.k==='surv'&&!m.down;
    const want=(()=>{
      if(m.down||m.dead){ch.wasDown=true;return['death_front',1.1]}
      if(ch.wasDown){ch.wasDown=false;ch.lock=2.0;ch.gu=true;return['getup',1.6]}
      if(ch.gu&&ch.lock>0)return['getup',1.6];
      if(G.t-(m.hitT??-9)<.4&&G.t-ch.hitSeen>.8){ch.hitSeen=G.t;ch.lock=.45;return['hit',1.5]}
      if(ch.lock>0&&ch.cur==='hit')return['hit',1.5];
      if(m.smokeT!=null&&G.t-m.smokeT<.9&&G.t-ch.smSeen>1.5){ch.smSeen=G.t;ch.lock=.9;return['throw',3.2]}
      if(ch.lock>0&&ch.cur==='throw')return['throw',3.2];
      if(carrying&&moving)return['walk_rifle',.8];
      if(moving)return['run',.85];
      if(shooting)return['fire',1];
      if(m.working&&m.task&&(m.task.k==='surv'||m.task.k==='revive'))return['crouch',1];
      return['idle',1]})();
    ch.lock=Math.max(0,ch.lock-ts);if(ch.lock<=0)ch.gu=false;
    play(ch,want[0],want[0]==='hit'?.05:.2,want[1]);
    if(ch.cur==='run'||ch.cur==='walk_rifle')ch.acts[ch.cur].setEffectiveTimeScale(want[1]*clamp(ch.v/T.speed,.5,1.2));
    if(!m.down&&!m.dead){const tg=shooting&&m.tgt?{x:m.tgt.x-m.x,y:m.tgt.y-m.y}:moving?{x:vx,y:vz}:null;if(tg)faceTo(ch,tg.x,tg.y,dt,12)}
    if(ch.flash)ch.flash.visible=shooting&&((t*16|0)%2===0)&&!m.down;
    if(live)ch.mixer.update(dt)});
  // 敵
  const seen=new Set();
  for(const c of G.clusters){seen.add(c);let e=C3.en.get(c);
    if(!e){e={ch:[],c};for(let k=0;k<c.n;k++){const ch=mkChar(AS.enemy,CS);ch.root.visible=false;scene.add(ch.root);play(ch,'idle',0);ch.mixer.update(Math.random()*2);e.ch.push(ch)}C3.en.set(c,e)}
    const vis=(c.seenA||0)>.04;
    e.ch.forEach((ch,k)=>{ch.root.visible=vis;if(!vis)return;
      const ox=EOFF[k][0],oz=EOFF[k][1];const x=c.x+ox,z=c.y+oz;ch.root.position.set(x,0,z);
      const {vx,vz}=velOf(ch,x,z,dt||.016);const shooting=G.t-(c.shotT??-9)<.25,moving=ch.v>.8;
      const tg=c.type==='squad'&&c.tm?c.tm:H;
      if(moving&&!(shooting&&false))play(ch,c.type==='squad'?'run':'walk_rifle',.2,c.type==='squad'?.9:.85);
      else if(shooting||c.reached)play(ch,'fire',.15,1);else play(ch,'idle',.2,1);
      if(ch.cur==='run'||ch.cur==='walk_rifle')ch.acts[ch.cur].setEffectiveTimeScale(.9*clamp(ch.v/T.enemySp,.5,1.2));
      if(shooting||c.reached)faceTo(ch,tg.x-x,tg.y-z,dt,10);else if(moving)faceTo(ch,vx,vz,dt,8);
      if(ch.flash)ch.flash.visible=shooting&&((t*16|0)%2===0);
      if(live)ch.mixer.update(dt)})}
  for(const [c,e] of [...C3.en]){if(!seen.has(c)){C3.en.delete(c);for(const ch of e.ch){ch.flash&&(ch.flash.visible=false);play(ch,Math.random()<.5?'death_front':'death_back',.1,1.15);ch.age=0;C3.ghosts.push(ch)}}}
  for(const g of [...C3.ghosts]){g.age+=ts;if(live)g.mixer.update(dt);if(g.age>4)g.root.position.y-=ts*2.5;if(g.age>6){scene.remove(g.root);C3.ghosts.splice(C3.ghosts.indexOf(g),1)}}
  renderer.render(scene,cam)}
