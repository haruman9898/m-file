/* ================= 3D レイヤー（Three.js） =================
   シミュレーションはモックと同一。描画だけ 3D（傾けた正投影カメラ）にして、2D は上に重ねる補助表示。 */
const ELEV=46*Math.PI/180,SINE=Math.sin(ELEV),COSE=Math.cos(ELEV);
const CS=4.5,HS=30;           // 人物の拡大率（ゲーム縮尺）／ヘリの全長[m]
let CHH=30,ENH=30,ASSETS_READY=false;
const gl=$('#gl');
const renderer=new THREE.WebGLRenderer({canvas:gl,antialias:true,powerPreference:'high-performance'});
renderer.setClearColor(0x0b120d);renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;
const scene=new THREE.Scene();
const cam=new THREE.OrthographicCamera(-1,1,1,-1,1,900);
function camSetup(){
  renderer.setPixelRatio(Math.min(devicePixelRatio||1,2));renderer.setSize(W,Hh,false);
  const sc=V.sc;cam.left=-W/2/sc;cam.right=W/2/sc;cam.top=V.cy/sc;cam.bottom=-(Hh-V.cy)/sc;
  cam.updateProjectionMatrix();camPlace();CHH=1.8*CSnow()*sc*COSE;ENH=CHH}
function camPlace(){const D=400,ox=V.ox||0,oy=V.oy||0;cam.position.set(ox,D*SINE,oy+D*COSE);cam.lookAt(ox,0,oy);cam.updateMatrixWorld();sun.position.set(ox-90,85,oy+45);sun.target.position.set(ox,0,oy);sun.target.updateMatrixWorld()}
const CSnow=()=>[CS,CS*1.3,CS*.5][S.zoom|0];
function camFollow(dt){const G=S.G;let tx=0,ty=0;if(G&&(S.zoom|0)===2){let n=0;for(const m of G.mem)if(!m.dead){tx+=m.x;ty+=m.y;n++}if(n){tx/=n;ty/=n}if(S.sel&&alive(S.sel)){tx=S.sel.x;ty=S.sel.y}}
  const k=Math.min(1,dt*3);V.ox+=(tx-V.ox)*k;V.oy+=(ty-V.oy)*k;camPlace();CHH=1.8*CSnow()*V.sc*COSE;ENH=CHH}
scene.add(new THREE.HemisphereLight(0xaec4e8,0x3a3a22,.75));
const sun=new THREE.DirectionalLight(0xffe2b0,3.2);sun.position.set(-90,85,45);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
{const c=sun.shadow.camera;c.left=-150;c.right=150;c.top=110;c.bottom=-110;c.near=10;c.far=400;sun.shadow.bias=-.0006;sun.shadow.normalBias=.4}scene.add(sun,sun.target);
// 地面：草・土・乾草のまだら＋畝の畑
{const c=document.createElement('canvas');c.width=c.height=1024;const g=c.getContext('2d');g.fillStyle='#4a5a30';g.fillRect(0,0,1024,1024);const R=rng(5);
 const blot=(col,n,rmin,rmax,al)=>{for(let i=0;i<n;i++){const x=R()*1024,y=R()*1024,r=rmin+R()*(rmax-rmin);const gr=g.createRadialGradient(x,y,0,x,y,r);gr.addColorStop(0,col.replace('A',al));gr.addColorStop(1,col.replace('A',0));g.fillStyle=gr;for(const ox of[-1024,0,1024])for(const oy of[-1024,0,1024]){g.save();g.translate(ox,oy);g.beginPath();g.arc(x,y,r,0,7);g.fill();g.restore()}}};
 blot('rgba(110,100,55,A)',40,40,120,.55);blot('rgba(60,80,38,A)',50,30,110,.6);blot('rgba(120,105,70,A)',22,30,90,.5);blot('rgba(35,55,30,A)',30,20,70,.5);
 for(let i=0;i<9000;i++){const t=R();g.fillStyle=`rgba(${60+t*70|0},${75+t*60|0},${30+t*30|0},${.18+R()*.3})`;g.fillRect(R()*1024,R()*1024,1+R()*2,2+R()*5)}
 const tx=new THREE.CanvasTexture(c);tx.wrapS=tx.wrapT=THREE.RepeatWrapping;tx.repeat.set(9,9);tx.colorSpace=THREE.SRGBColorSpace;tx.anisotropy=8;
 const ground=new THREE.Mesh(new THREE.PlaneGeometry(900,900).rotateX(-Math.PI/2),new THREE.MeshStandardMaterial({map:tx,roughness:1}));ground.receiveShadow=true;scene.add(ground);
 // 着陸帯（踏み固めた土）
 const cl=document.createElement('canvas');cl.width=cl.height=256;const q=cl.getContext('2d'),gr=q.createRadialGradient(128,128,20,128,128,128);gr.addColorStop(0,'rgba(128,108,74,.95)');gr.addColorStop(.75,'rgba(108,94,62,.8)');gr.addColorStop(1,'rgba(100,90,60,0)');q.fillStyle=gr;q.fillRect(0,0,256,256);
 for(let i=0;i<500;i++){q.fillStyle=`rgba(${70+R()*50|0},${60+R()*40|0},40,.25)`;q.fillRect(R()*256,R()*256,2+R()*4,1+R()*2)}
 const clear=new THREE.Mesh(new THREE.PlaneGeometry(64,64).rotateX(-Math.PI/2),new THREE.MeshStandardMaterial({map:new THREE.CanvasTexture(cl),transparent:true,depthWrite:false,roughness:1}));clear.position.y=.06;clear.receiveShadow=true;scene.add(clear)}
// 木・茂み・岩・乾草ロール（インスタンス）
const PROPS=(()=>{const R=rng(321),mk=(geo,mat,n)=>{const m=new THREE.InstancedMesh(geo,mat,n);m.castShadow=true;m.receiveShadow=true;scene.add(m);return m};
 const std=(c,f=true)=>new THREE.MeshStandardMaterial({color:c,roughness:.95,flatShading:f});
 const pos=[];for(let i=0;i<360;i++){const x=(R()*2-1)*190,z=(R()*2-1)*125;if(Math.hypot(x/1.5,z)<60)continue;pos.push({x,z,s:.7+R()*.7,t:R(),k:R()<.45?0:1})}
 const bush=[],rock=[],bale=[];for(let i=0;i<220;i++){const x=(R()*2-1)*150,z=(R()*2-1)*100;if(Math.hypot(x/1.4,z)<26)continue;const k=R();(k<.55?bush:k<.8?rock:bale).push({x,z,s:.6+R()*.9,t:R()})}
 const o={pos,bushA:bush,rockA:rock,baleA:bale,
  cone:mk(new THREE.ConeGeometry(3,11,7).translate(0,8.5,0),std(0xffffff),pos.length),
  crown:mk(new THREE.IcosahedronGeometry(4.2,1).scale(1,.85,1).translate(0,8.5,0),std(0xffffff),pos.length),
  trunk:mk(new THREE.CylinderGeometry(.5,.8,5,6).translate(0,2.5,0),std(0x4a3524,false),pos.length*2),
  bush:mk(new THREE.IcosahedronGeometry(1.6,1).scale(1,.7,1).translate(0,.9,0),std(0xffffff),bush.length),
  rock:mk(new THREE.DodecahedronGeometry(1.4,0).translate(0,.6,0),std(0x6f6c63),rock.length),
  bale:mk(new THREE.CylinderGeometry(1.5,1.5,2.2,12).rotateZ(Math.PI/2).translate(0,1.5,0),std(0xb59a52,false),bale.length)};return o})();
function placeTrees(sv,hut){const P=PROPS,m=new THREE.Matrix4(),col=new THREE.Color(),q=new THREE.Quaternion(),e=new THREE.Euler();
 const ok=(x,z)=>!(sv&&Math.hypot(x-sv.x,z-sv.y)<12)&&!(hut&&Math.hypot(x-hut.x,z-hut.z)<10);
 let nc=0,nk=0,nt=0;for(const p of P.pos){if(!ok(p.x,p.z))continue;const s=p.s;
  if(p.k===0){m.compose(new THREE.Vector3(p.x,0,p.z),q.identity(),new THREE.Vector3(s*.8,s*(.55+p.t*.35),s*.8));P.cone.setMatrixAt(nc,m);col.setRGB(.06+p.t*.06,.2+p.t*.1,.1+p.t*.05);P.cone.setColorAt(nc,col);nc++}
  else{m.compose(new THREE.Vector3(p.x,0,p.z),q.identity(),new THREE.Vector3(s*.8,s*.7,s*.8));P.crown.setMatrixAt(nk,m);col.setRGB(.16+p.t*.12,.27+p.t*.12,.07+p.t*.05);P.crown.setColorAt(nk,col);nk++}
  m.compose(new THREE.Vector3(p.x,0,p.z),q.identity(),new THREE.Vector3(s*.8,s*.7,s*.8));P.trunk.setMatrixAt(nt++,m)}
 P.cone.count=nc;P.crown.count=nk;P.trunk.count=nt;
 let n=0;for(const p of P.bushA){if(!ok(p.x,p.z))continue;m.compose(new THREE.Vector3(p.x,0,p.z),q.identity(),new THREE.Vector3(p.s,p.s,p.s));P.bush.setMatrixAt(n,m);col.setRGB(.12+p.t*.1,.25+p.t*.1,.07);P.bush.setColorAt(n,col);n++}P.bush.count=n;
 n=0;for(const p of P.rockA){if(!ok(p.x,p.z))continue;q.setFromEuler(e.set(p.t*3,p.t*9,0));m.compose(new THREE.Vector3(p.x,0,p.z),q,new THREE.Vector3(p.s,p.s*.7,p.s*1.2));P.rock.setMatrixAt(n++,m)}P.rock.count=n;
 n=0;for(const p of P.baleA){if(!ok(p.x,p.z))continue;q.setFromEuler(e.set(0,p.t*3.14,0));m.compose(new THREE.Vector3(p.x,0,p.z),q,new THREE.Vector3(.9,.9,.9));P.bale.setMatrixAt(n++,m)}P.bale.count=n;
 for(const k of ['cone','crown','trunk','bush','rock','bale']){P[k].instanceMatrix.needsUpdate=true;if(P[k].instanceColor)P[k].instanceColor.needsUpdate=true}}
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
  heliObj=hg;scene.add(hg);hg.traverse(o=>{if(o.isMesh)o.castShadow=true});
  h.traverse(o=>{if(/rotor_main|rotor_tail/.test(o.name))rotors.push(o)});
  const hut=AS.hut.scene.clone(true);hutObj=new THREE.Group();hutObj.add(hut);fit(hut,11,'x');hut.traverse(o=>{if(o.isMesh){o.castShadow=o.receiveShadow=true}});scene.add(hutObj);
  const sv=AS.survivor.scene.clone(true);sv.traverse(q=>{if(q.isMesh){const ms=Array.isArray(q.material)?q.material:[q.material];ms.forEach(m=>{if(m.emissive)m.emissive.setRGB(.12,.07,.03)})}});fit(sv,1.8*CS*.95,'y');survObj=new THREE.Group();survObj.add(sv);sv.rotation.x=-Math.PI/2;
  const bb=new THREE.Box3().setFromObject(survObj);sv.position.y+=-bb.min.y+.1;survObj.traverse(o=>{if(o.isMesh)o.castShadow=true});scene.add(survObj);survObj.visible=false;hutObj.visible=false}

/* ---- キャラクター ---- */
function mkChar(src,scale,tint){
  const root=new THREE.Group(),obj=SkeletonUtils.clone(src.scene);obj.scale.setScalar(scale);root.add(obj);
  obj.traverse(o=>{if(o.isMesh||o.isSkinnedMesh){o.frustumCulled=false;o.castShadow=true;const ms=Array.isArray(o.material)?o.material:[o.material];ms.forEach(m=>{if(m.metalness!=null){m.metalness=0;m.roughness=.85;}})}});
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
  hutObj.position.set(G.surv.x*.75-15,0,G.surv.y*.75-12);placeTrees(G.surv,hutObj.position);hutObj.visible=true;survObj.visible=true;
  for(const m of G.mem){const ch=mkChar(AS.soldier,CS);ch.prevDown=false;ch.hitSeen=-9;ch.smSeen=-9;scene.add(ch.root);play(ch,'idle',0);C3.mem.push(ch)}}
const EOFF=[[0,0],[-5,3],[5,-3],[-3,-5]];
function sync3d(t,dt){
  const G=S.G;if(!ASSETS_READY){renderer.render(scene,cam);return}
  if(G!==C3.G)reset3d(G);
  if(heliObj){for(const r of rotors)r.rotation.y+=dt*(S.phase==='play'?26:8);
    const sh=G&&G.heliHitT!=null&&G.t-G.heliHitT<.3?(Math.random()-.5)*.8:0;heliObj.position.set(sh,0,sh*.5)}
  if(!G){survObj.visible=false;renderer.render(scene,cam);return}
  const live=!G.paused&&!G.over;const ks=CSnow()/CS;for(const ch of C3.mem)ch.root.scale.setScalar(ks);for(const e of C3.en.values())e.ch.forEach(c=>c.root.scale.setScalar(ks));for(const g of C3.ghosts)g.root.scale.setScalar(ks);const ts=live?dt:0;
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
