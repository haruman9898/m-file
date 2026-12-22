// C++ procedural leg (legor / mechanism / black+red cables) fitted to the 4-view silhouettes -> mesh dump + GLB
// Axes: +Y up, +Z front, +X = screen right in the front view. Origin: x=0 centre line, y=0 at the soles.
#include "glb.h"
#include <cstdio>
#include <functional>
using namespace std;
static const float PI=(float)M_PI;
static float clampf(float v,float a,float b){return v<a?a:(v>b?b:v);}
static float sgnpow(float v,float p){ return (v<0?-1.f:1.f)*pow(fabs(v),p); }
static float lerpTab(const float*Y,const float*V,int n,float y){ if(y<=Y[0])return V[0]; for(int i=0;i+1<n;i++) if(y<=Y[i+1]){ float t=(y-Y[i])/(Y[i+1]-Y[i]); t=t*t*(3-2*t); return V[i]*(1-t)+V[i+1]*t;} return V[n-1]; }


static vector<float> PY,PXC,PHW,PZC,PHD;
static void loadProfile(const char*path){ FILE*f=fopen(path,"r"); if(!f){fprintf(stderr,"no %s\n",path);exit(1);} int n; fscanf(f,"%d",&n); for(int i=0;i<n;i++){ float y,a,b,c,d; fscanf(f,"%f %f %f %f %f",&y,&a,&b,&c,&d); PY.push_back(y);PXC.push_back(a);PHW.push_back(b);PZC.push_back(c);PHD.push_back(d);} fclose(f); }
static float tab(const vector<float>&v,float y){ float f=clampf(y,0,1)/0.01f; int i=min((int)f,(int)v.size()-2); float t=f-i; return v[i]*(1-t)+v[i+1]*t; }
static float XC(float y){return tab(PXC,y);} static float ZC(float y){return tab(PZC,y);}
static float HW(float y){return tab(PHW,y);} static float HD(float y){return tab(PHD,y);}
static Mesh armor, mech, cblk, cred;
static const V3 GR{0.7f,0.7f,0.7f}, GD{0.64f,0.64f,0.64f}, DKP{0.2f,0.2f,0.2f};   // grey metal (baked as flat two-tone), DKP = black piston sleeve
static float smooth01(float t){ t=clampf(t,0,1); return t*t*(3-2*t); }
// point on leg s (+1 / -1) at height y, angle th from the front (+ toward the outer side)
static V3 legPt(int s,float y,float thDeg,float kx,float kf,float kb,float n=2.7f){ float th=thDeg*PI/180, c=cos(th); return {s*(XC(y)+HW(y)*kx*sgnpow(sin(th),2.f/n)),y,ZC(y)+HD(y)*(c>0?kf:kb)*sgnpow(c,2.f/n)}; }
// ellipsoid with radii r, rotated about Z (roll) then X (pitch)
static V3 ETINT{1,1,1};
static void ellipsoid(Mesh&m,V3 c,V3 r,float rollDeg,float pitchDeg,int NU,int NV,float e=1.f,bool flat=false){
  float cr=cos(rollDeg*PI/180),sr=sin(rollDeg*PI/180),cp=cos(pitchDeg*PI/180),sp=sin(pitchDeg*PI/180);
  vector<vector<int>> g; int top=-1,bot=-1;
  auto place=[&](V3 p){ V3 q{p.x*cr-p.y*sr,p.x*sr+p.y*cr,p.z}; V3 w{q.x,q.y*cp-q.z*sp,q.y*sp+q.z*cp}; return c+w; };
  size_t i0=m.idx.size();
  top=m.addV(place({0,r.y,0}),ETINT); bot=m.addV(place({0,-r.y,0}),ETINT);
  auto SP=[&](float v){ return sgnpow(v,e); };
  for(int v=1;v<NV;v++){ float t=PI*v/NV; vector<int> row; for(int u=0;u<NU;u++){ float a=2*PI*u/NU; row.push_back(m.addV(place({r.x*SP(sin(t))*SP(cos(a)),r.y*SP(cos(t)),r.z*SP(sin(t))*SP(sin(a))}),ETINT)); } g.push_back(row); }
  for(int u=0;u<NU;u++){ int w=(u+1)%NU; m.tri(top,g[0][w],g[0][u]); m.tri(bot,g[NV-2][u],g[NV-2][w]); }
  for(int v=0;v+1<NV-1;v++) for(int u=0;u<NU;u++){ int w=(u+1)%NU; m.quad(g[v][u],g[v][w],g[v+1][w],g[v+1][u]); }
  // orientation by signed volume
  double vol=0; for(size_t i=i0;i<m.idx.size();i+=3){ V3 a=m.pos[m.idx[i]],b=m.pos[m.idx[i+1]],d=m.pos[m.idx[i+2]]; vol+=dot(a,cross(b,d)); }
  if(vol<0) for(size_t i=i0;i<m.idx.size();i+=3) swap(m.idx[i+1],m.idx[i+2]);
  if(flat){   // un-weld this primitive so every triangle gets its own (flat) normal: faceted armour look
    vector<uint32_t> ni; for(size_t i=i0;i<m.idx.size();i+=3){ for(int k=0;k<3;k++){ int o=m.idx[i+k]; ni.push_back(m.addV(m.pos[o],m.col[o])); } }
    m.idx.resize(i0); for(auto q:ni) m.idx.push_back(q); }
}
static vector<V3> catmull(const vector<V3>&c,int per){
  vector<V3> o; int n=c.size();
  for(int i=0;i<n-1;i++){ V3 p0=c[max(0,i-1)],p1=c[i],p2=c[i+1],p3=c[min(n-1,i+2)];
    for(int k=0;k<per;k++){ float t=(float)k/per,t2=t*t,t3=t2*t;
      o.push_back(((p1*2.f)+(p2-p0)*t+(p0*2.f-p1*5.f+p2*4.f-p3)*t2+(p1*3.f-p0-p2*3.f+p3)*t3)*0.5f); } }
  o.push_back(c.back()); return o;
}
static void cable(Mesh&m,vector<V3> ctrl,float r,vector<float> collars,int S,float step=0.02f,float collarScale=1.3f,float collarW=0.01f){
  vector<V3> d=catmull(ctrl,24); vector<float> L(d.size(),0);
  for(size_t i=1;i<d.size();i++) L[i]=L[i-1]+len(d[i]-d[i-1]);
  float tot=L.back(); vector<float> ss; for(float s=0;s<tot;s+=step) ss.push_back(s); ss.push_back(tot);
  auto radiusAt=[&](float s){ float k=1; for(float f:collars){ float c=f*tot; float a=fabs(s-c); if(a<collarW) k=max(k,collarScale); else if(a<collarW+0.004f) k=max(k,1+(collarScale-1)*(1-(a-collarW)/0.004f)); } return r*k; };
  for(float f:collars){ float c=f*tot; for(float o:{-collarW-0.004f,-collarW,collarW,collarW+0.004f}) ss.push_back(clampf(c+o,0,tot)); }
  sort(ss.begin(),ss.end()); ss.erase(unique(ss.begin(),ss.end(),[](float a,float b){return fabs(a-b)<1e-4f;}),ss.end());
  vector<V3> P; vector<float> R; size_t j=0;
  for(float s:ss){ while(j+2<L.size() && L[j+1]<s) j++; float f=(s-L[j])/max(1e-6f,L[j+1]-L[j]); f=clampf(f,0,1); P.push_back(d[j]*(1-f)+d[j+1]*f); R.push_back(radiusAt(s)); }
  addTube(m,P,R,S);
}

// hollow thruster: barrel (r) + wider rim ring + open mouth with a recessed floor. axis = unit direction, mouth at c+axis*len
static void thruster(Mesh&m,V3 c,V3 ax,float r,float len,int S=28,float rimW=0.016f,float depth=0.04f,bool bands=true,bool lens=false){
  V3 T=norm(ax); V3 u0=fabs(T.y)<0.9f? V3{0,1,0}:V3{1,0,0}; V3 u=norm(u0-T*dot(u0,T)); V3 v=cross(T,u);
  auto ring=[&](float d,float rad,V3 tint={1,1,1}){ vector<int> o; for(int k=0;k<S;k++){ float a=2*PI*k/S; o.push_back(m.addV(c+T*d+(u*cos(a)+v*sin(a))*rad,tint)); } return o; };
  const V3 DK{0.2f,0.2f,0.2f}, GR{0.7f,0.7f,0.7f}, GD{0.64f,0.64f,0.64f};   // DK = dark bore, GR = grey barrel metal (both baked as flat colours; only the mouth ring takes the painting)
  float rimR=r*1.14f, rin=r*0.78f, dRim=len-rimW, dFloor=len-depth;
  auto wall=[&](vector<int>&a,vector<int>&b,bool outward){ for(int k=0;k<S;k++){ int k2=(k+1)%S; if(outward) m.quad(a[k],a[k2],b[k2],b[k]); else m.quad(a[k],b[k],b[k2],a[k2]); } };
  auto annulus=[&](vector<int>&in,vector<int>&out){ for(int k=0;k<S;k++){ int k2=(k+1)%S; m.quad(in[k],out[k],out[k2],in[k2]); } };
  auto b0=ring(0,r,GR), b1=ring(dRim,r,GR); wall(b0,b1,true);                     // barrel
  auto s0=ring(dRim,r,GD), s1=ring(dRim,rimR,GD); annulus(s0,s1);                 // step out to the rim
  auto r0=ring(dRim,rimR,GD), r1=ring(len,rimR,GD); wall(r0,r1,true);             // rim outer wall
  auto f0=ring(len,rin,GR), f1=ring(len,rimR,GR); annulus(f0,f1);                 // front face of the rim
  auto i0=ring(len,rin,DK), i1=ring(dFloor,rin,DK); wall(i0,i1,false);      // inner wall (dark)
  int cf=m.addV(c+T*dFloor,DK); auto fl=ring(dFloor,rin,DK); for(int k=0;k<S;k++){ int k2=(k+1)%S; m.tri(cf,fl[k],fl[k2]); }   // recessed floor (dark)
  if(bands) for(float f:{0.30f,0.52f,0.74f}){ float d0=dRim*f; addCyl(m,c+T*d0,c+T*(d0+0.012f),r*1.08f,r*1.08f,S,GD); }   // dark bands around the barrel
  if(lens){ addCyl(m,c+T*(dFloor+0.002f),c+T*(dFloor+0.012f),rin*0.62f,rin*0.62f,S,GD); addCyl(m,c+T*(dFloor+0.012f),c+T*(dFloor+0.020f),rin*0.34f,rin*0.34f,S,GR); }   // lens-like concentric rings in the bore
  int cb=m.addV(c,GR); auto bk=ring(0,r,GR); for(int k=0;k<S;k++){ int k2=(k+1)%S; m.tri(cb,bk[k2],bk[k]); }   // closed back end (an open back end showed as thin slivers)
}
static void dumpMesh(const string&path,vector<Mesh*>&ms,vector<MatDef>&mats){
  FILE*f=fopen(path.c_str(),"wb"); int n=ms.size(); fwrite(&n,4,1,f);
  for(int i=0;i<n;i++){ Mesh&m=*ms[i]; char nm[32]={0}; snprintf(nm,32,"%s",m.name.c_str()); fwrite(nm,32,1,f); int nv=m.pos.size(),nt=m.idx.size()/3; fwrite(&nv,4,1,f);fwrite(&nt,4,1,f);
    float c[3]={mats[i].r,mats[i].g,mats[i].b}; fwrite(c,12,1,f); fwrite(&mats[i].metal,4,1,f); fwrite(&mats[i].rough,4,1,f); int ht=0; fwrite(&ht,4,1,f);
    fwrite(m.pos.data(),12,nv,f);fwrite(m.nrm.data(),12,nv,f);fwrite(m.col.data(),12,nv,f);fwrite(m.uv.data(),8,nv,f); fwrite(m.idx.data(),12,nt,f);} fclose(f); }


// finger: chain of capsules from p0 along dir (unit), segment lengths L[], radius r0->r1, curl (deg per joint, toward +z)
static void fixWinding(Mesh&m,size_t i0){ V3 c{0,0,0}; int n=0; for(size_t i=i0;i<m.idx.size();i++){ c=c+m.pos[m.idx[i]]; n++; } c=c*(1.f/n); double v=0; for(size_t i=i0;i<m.idx.size();i+=3){ V3 a=m.pos[m.idx[i]]-c,b=m.pos[m.idx[i+1]]-c,d=m.pos[m.idx[i+2]]-c; v+=dot(a,cross(b,d)); } if(v<0) for(size_t i=i0;i<m.idx.size();i+=3) swap(m.idx[i+1],m.idx[i+2]); }
// flat chamfered bar from p to q: width w (in the hand plane), thickness t (along x); flat faces (un-welded)
static void bar(Mesh&m,V3 p,V3 q,float w0,float t0,float w1,float t1){
  V3 d=norm(q-p); V3 tx=norm(V3{1,0,0}-d*d.x); V3 wd=norm(cross(d,tx));
  auto ring=[&](V3 c,float w,float t){ float ch=0.28f*min(w,t); vector<V3> r; float a=t/2,b=w/2;
    float P[8][2]={{a,-b+ch},{a,b-ch},{a-ch,b},{-a+ch,b},{-a,b-ch},{-a,-b+ch},{-a+ch,-b},{a-ch,-b}}; for(auto&k:P) r.push_back(c+tx*k[0]+wd*k[1]); return r; };
  auto A=ring(p,w0,t0),B=ring(q,w1,t1); size_t i0=m.idx.size();
  auto tri=[&](V3 a,V3 b,V3 c){ m.tri(m.addV(a),m.addV(b),m.addV(c)); };
  for(int k=0;k<8;k++){ int k2=(k+1)%8; tri(A[k],B[k],B[k2]); tri(A[k],B[k2],A[k2]); }
  for(int k=1;k<7;k++){ tri(A[0],A[k],A[k+1]); tri(B[0],B[k+1],B[k]); }
  fixWinding(m,i0);
}

// extruded chamfered plate: coplanar(ish) outline O, extruded +-t/2 along axis n
static void slab(Mesh&m,const vector<V3>&O,V3 ax,float t,float bulge=0.f){
  int n=O.size(); V3 c{0,0,0}; for(auto&q:O) c=c+q; c=c*(1.f/n); ax=norm(ax);
  auto at=[&](int k,float off,float sc){ return c+(O[k]-c)*sc+ax*off; };
  float xs[4]={-t/2,-t/5,t/5,t/2}, sc[4]={0.88f,1.0f,1.0f,0.88f};
  size_t i0=m.idx.size();
  // shared vertices: smooth shading over the rim and over each face (no flat facets), crisp edge between rim and face
  vector<vector<int>> R(4,vector<int>(n)); for(int l=0;l<4;l++) for(int k=0;k<n;k++) R[l][k]=m.addV(at(k,xs[l],sc[l]));
  for(int l=0;l<3;l++) for(int k=0;k<n;k++){ int k2=(k+1)%n; m.tri(R[l][k],R[l+1][k],R[l+1][k2]); m.tri(R[l][k],R[l+1][k2],R[l][k2]); }
  for(int side=0;side<2;side++){ int l=side?3:0; vector<int> F(n); for(int k=0;k<n;k++) F[k]=m.addV(at(k,xs[l],sc[l])); int cc=m.addV(c+ax*(xs[l]+(side?bulge:-bulge)));
    for(int k=0;k<n;k++){ int k2=(k+1)%n; if(side) m.tri(cc,F[k2],F[k]); else m.tri(cc,F[k],F[k2]); } }
  fixWinding(m,i0);
}
// pixel helpers: coordinates read on the 2x crops of the four drawings
static float PYv(float Y){ return (1425-(560+Y*0.5f))/868.f; }
static float RZ(float X){ return (900+X*0.5f-1060)/868.f; }          // right view: z
static float FX(float X){ return (180+X*0.5f-416)/868.f; }           // front view: x
static float BX(float X){ return -(1460+X*0.5f-1688)/868.f; }        // back view: x
// plate on the outer flank of leg s, outline given on the right-view drawing
static void flank(Mesh&m,int s,vector<pair<float,float>> P,float f,float t){ vector<V3> O; float th=0; for(auto&q:P){ float y=PYv(q.second); th=max(th,HW(y)*0.40f); }
  for(auto&q:P){ float y=PYv(q.second); O.push_back({s*(XC(y)+HW(y)*f-th*0.5f),y,RZ(q.first)}); } slab(m,O,{(float)s,0,0},max(t,th),0.006f); }
// curved armour shell over the core
static void shell(Mesh&m,int s,float y0,float y1,float t0,float t1,float lift,float ch,int NA=28,int NY=16,float kx=0.93f,float kf=0.93f,float kb=0.93f,float innerDrop=0.f,float sideDrop=0.f){
  auto BOT=[&](float th){ float sn=sin(th*PI/180); return y0-sideDrop*sn*sn; };   // arched lower edge (notch in the middle, longer at the sides)
  auto TOP=[&](float th){ float sn=sin(th*PI/180); return y1-innerDrop*(smooth01((-sn+0.2f)/1.0f)+0.55f*sn*sn); };   // slanted, rounded top edge
  vector<vector<int>> g(NY+1,vector<int>(NA+1));
  auto pt=[&](float y,float th,float off){ V3 b=legPt(s,y,th,kx,kf,kb); V3 dth=legPt(s,y,th+0.5f,kx,kf,kb)-legPt(s,y,th-0.5f,kx,kf,kb), dy=legPt(s,y+0.004f,th,kx,kf,kb)-legPt(s,y-0.004f,th,kx,kf,kb); V3 nr=norm(cross(dth,dy)); V3 cen{s*XC(y),y,ZC(y)}; if(dot(nr,b-cen)<0) nr=nr*-1.f; return b+nr*off; };
  size_t i0=m.idx.size();
  auto TH=[&](int i){ return t0+(t1-t0)*i/(float)NA; };
  auto YY=[&](int j,int i){ return BOT(TH(i))+(TOP(TH(i))-BOT(TH(i)))*j/(float)NY; };
  for(int j=0;j<=NY;j++) for(int i=0;i<=NA;i++){ float fy=(float)j/NY, fa=(float)i/NA; float e=min(min(fy,1-fy)*(y1-y0), min(fa,1-fa)*(t1-t0)*0.0013f); float off=lift*(0.3f+0.7f*smooth01(e/ch)); g[j][i]=m.addV(pt(YY(j,i),TH(i),off)); }
  for(int j=0;j<NY;j++) for(int i=0;i<NA;i++) m.quad(g[j][i],g[j+1][i],g[j+1][i+1],g[j][i+1]);
  auto skirt=[&](int j,int i,int j2,int i2){ int a=g[j][i],b=g[j2][i2]; int c=m.addV(pt(YY(j2,i2),TH(i2),-0.006f)),d=m.addV(pt(YY(j,i),TH(i),-0.006f)); m.quad(a,b,c,d); };
  for(int i=0;i<NA;i++){ skirt(0,i+1,0,i); skirt(NY,i,NY,i+1); }
  for(int j=0;j<NY;j++){ skirt(j,0,j+1,0); skirt(j+1,NA,j,NA); }
  double sc=0; for(size_t k=i0;k<m.idx.size();k+=3){ V3 a=m.pos[m.idx[k]],b=m.pos[m.idx[k+1]],c=m.pos[m.idx[k+2]]; V3 n2=cross(b-a,c-a); V3 cen=(a+b+c)*(1.f/3); V3 axis{s*XC(cen.y),cen.y,ZC(cen.y)}; sc+=dot(n2,cen-axis); }
  if(sc<0) for(size_t k=i0;k<m.idx.size();k+=3) swap(m.idx[k+1],m.idx[k+2]);
}
// closed loft of one leg's core; the back is recessed where the drawing shows open mechanism
static float backK(float y,float thDeg){ auto dip=[&](float a,float b){ return smooth01((y-a)/0.055f)*smooth01((b-y)/0.055f); };   // shallow, gently ramped recess behind the pistons and in the calf
  return 0.90f-0.30f*max(dip(0.47f,0.64f),dip(0.12f,0.35f)); }
static const bool BODY=getenv("BODY")!=nullptr;   // 全身組み立て用の形（単体の脚の出力は変えない）
static void legLoft(Mesh&m,int s,float y0,float y1,float step,int S){
  size_t i0=m.idx.size(); vector<vector<int>> ring; vector<float> ys; for(float y=y0;y<y1+1e-4f;y+=step) ys.push_back(min(y,y1));
  for(float y:ys){ vector<int> r; float tp=BODY?1.f-0.45f*smooth01((y-0.72f)/0.08f):1.f;   // 太ももの上端は絞る（平らな切り口が水平線に見えた）
    for(int i=0;i<S;i++) r.push_back(m.addV(legPt(s,y,360.f*i/S,0.90f*tp,0.90f*tp,backK(y,360.f*i/S)*tp))); ring.push_back(r); }
  for(size_t i=0;i+1<ring.size();i++) for(int k=0;k<S;k++){ int k2=(k+1)%S; m.quad(ring[i][k],ring[i+1][k],ring[i+1][k2],ring[i][k2]); }
  for(int e=0;e<2;e++){ auto&r=ring[e?ring.size()-1:0]; V3 c{0,0,0}; for(int i:r) c=c+m.pos[i]; c=c*(1.f/S); int ci=m.addV(c); for(int i=0;i<S;i++){ int j=(i+1)%S; if(e==0) m.tri(ci,r[i],r[j]); else m.tri(ci,r[j],r[i]); } }
  fixWinding(m,i0);
}
static void drumX(Mesh&m,V3 c,float half,float r){ addCyl(m,c+V3{-half,0,0},c+V3{half,0,0},r,r,36);
  for(int d=-1;d<=1;d+=2){ addCyl(m,c+V3{d*(half-0.006f),0,0},c+V3{d*(half+0.006f),0,0},r*1.12f,r*1.12f,36); addCyl(m,c+V3{d*(half+0.005f),0,0},c+V3{d*(half+0.011f),0,0},r*0.72f,r*0.66f,32); addCyl(m,c+V3{d*(half+0.010f),0,0},c+V3{d*(half+0.015f),0,0},r*0.34f,r*0.30f,24); } }

static void buildLeg(int s){
  // --- dark core following the four silhouettes
  legLoft(mech,s,0.135f,0.800f,0.01f,44);
  // --- white armour: thigh front shell, thigh back shell, shin front shell, calf-top shell
  shell(armor,s,0.520f,0.782f,-72.f,72.f,0.012f,0.022f,28,16,0.93f,0.93f,0.93f,0.060f);
  shell(armor,s,0.612f,0.735f,112.f,248.f,0.012f,0.018f,28,12,0.93f,0.93f,0.92f,0.055f,0.070f);
  shell(armor,s,0.135f,0.425f,-105.f,105.f,0.010f,0.018f);
  shell(armor,s,0.362f,0.425f,118.f,242.f,0.010f,0.014f,24,8,0.93f,0.93f,0.92f,0.f,0.070f);
  // --- outer flank plates, outlines traced from the side drawing (so the painting lands exactly)
  flank(armor,s,{{200,192},{300,172},{392,262},{416,360},{368,446},{262,500},{172,405},{158,282}},0.99f,0.032f);      // hip cap
  flank(armor,s,{{262,512},{420,378},{478,432},{470,620},{445,762},{384,872},{300,800},{246,640},{232,532}},0.97f,0.026f); // thigh flank
  flank(armor,s,{{172,456},{232,520},{262,700},{214,716},{166,600}},0.90f,0.016f);                                  // upper back plate
  flank(armor,s,{{100,1062},{180,975},{270,970},{352,1062},{322,1180},{200,1212},{148,1150}},0.95f,0.018f);        // calf upper
  flank(armor,s,{{200,1212},{322,1180},{298,1330},{296,1478},{246,1516},{204,1440},{204,1300}},0.90f,0.016f);      // calf lower
  // --- hip socket: shallow grey discs on the outer face (textured from the side drawing), kept inside the silhouette
  { float y=PYv(290), z=RZ(286), x=XC(y)+HW(y)*(BODY?0.89f:0.93f);   // hip socket: clean stepped ring like the drawing
    auto D=[&](float x0,float x1,float r,V3 tint){ addCyl(mech,{s*x0,y,z},{s*x1,y,z},r,r,40,tint); };
    const V3 A1=BODY?V3{1,1,1}:GD, A2=BODY?V3{1,1,1}:GR;
    D(x-0.010f,x+0.008f,BODY?0.030f:0.035f,A1); D(x+0.007f,x+0.011f,0.026f,A2); D(x+0.010f,x+0.013f,0.020f,A1); D(x+0.012f,x+0.015f,0.014f,A2); }
  // --- knee: drum across the leg, boxy knee cap in front, piston rods from the thigh down the back
  { float y=PYv(915); V3 c{s*XC(y),y,RZ(268)}; drumX(mech,c,0.046f,0.034f); }
  { // knee cap: a single closed block lofted from the front-drawing outline (back face, shoulder, chamfered front face)
    float cy=PYv(910), cx=s*(XC(cy)); auto K=[&](float X,float Y,float z,float sc){ float y=cy+(PYv(Y)-cy)*sc; return V3{cx+s*(FX(X)-FX(222))*sc,y,z}; };
    float O[7][2]={{198,824},{248,826},{270,882},{262,984},{238,1004},{196,1000},{176,902}}; float Zs[4]={0.018f,0.050f,0.066f,0.072f}, Sc[4]={0.94f,1.0f,0.86f,0.62f};
    size_t i0=armor.idx.size(); const V3 KT{0.9f,0.9f,0.9f};
    vector<vector<V3>> R(4); for(int l=0;l<4;l++) for(auto&o:O) R[l].push_back(K(o[0],o[1],Zs[l],Sc[l]));
    auto tri=[&](V3 a,V3 b,V3 c){ armor.tri(armor.addV(a,KT),armor.addV(b,KT),armor.addV(c,KT)); };
    for(int l=0;l<3;l++) for(int k=0;k<7;k++){ int k2=(k+1)%7; tri(R[l][k],R[l+1][k],R[l+1][k2]); tri(R[l][k],R[l+1][k2],R[l][k2]); }
    for(int k=1;k<6;k++){ tri(R[0][0],R[0][k],R[0][k+1]); tri(R[3][0],R[3][k+1],R[3][k]); }
    fixWinding(armor,i0); }
  { float z=ZC(0.56f)-HD(0.56f)*0.80f;   // twin hydraulic cylinders behind the knee, placed exactly where the back drawing has them (so its painting lands on them)
    for(float X:{215.f,282.f}){ float x=s*BX(X);
      addCyl(mech,{x,0.645f,z+0.014f},{x,0.552f,z},0.0165f,0.0165f,10);
      addCyl(mech,{x,0.556f,z},{x,0.546f,z},0.0180f,0.0180f,10);
      addCyl(mech,{x,0.548f,z},{x,0.486f,-0.056f},0.0100f,0.0100f,8); } }
  // --- calf: thick cable down the back channel, the arcing hose of the side view, red lines
  { size_t v0=cblk.pos.size(); cable(cblk,{{s*XC(0.36f),PYv(1105),RZ(150)},{s*XC(0.33f),PYv(1125),RZ(96)},{s*XC(0.26f),PYv(1240),RZ(86)},{s*XC(0.19f),PYv(1370),RZ(116)},{s*XC(0.13f),PYv(1462),RZ(180)}},0.0068f,{},12,0.015f);
    addCyl(cred,{s*XC(0.345f),PYv(1120),RZ(108)},{s*XC(0.322f),PYv(1148),RZ(94)},0.0095f,0.0095f,10);
    for(size_t i=v0;i<cblk.col.size();i++) cblk.col[i]={0.2f,0.2f,0.2f};   // flat black
    addCyl(mech,{s*XC(0.355f),PYv(1098),RZ(152)},{s*XC(0.342f),PYv(1122),RZ(112)},0.0095f,0.0095f,10); addCyl(mech,{s*XC(0.14f),PYv(1440),RZ(166)},{s*XC(0.125f),PYv(1478),RZ(188)},0.0100f,0.0100f,10); }
  cable(cred,{{s*XC(0.37f),0.372f,ZC(0.37f)-HD(0.37f)*0.62f},{s*XC(0.33f),0.335f,ZC(0.33f)-HD(0.33f)*0.62f}},0.010f,{},10);
  cable(cred,{{s*(XC(0.66f)-0.030f),0.66f,ZC(0.66f)-0.050f},{s*(XC(0.58f)-0.020f),0.58f,ZC(0.58f)-0.040f},{s*XC(0.50f),0.50f,-0.058f}},0.006f,{},8);
  // --- ankle drum and the clawed foot (black bars traced from the side drawing)
  V3 A{s*XC(0.10f),PYv(1555),RZ(206)};
  drumX(mech,A,BODY?0.031f:0.040f,BODY?0.029f:0.031f);
  auto F=[&](float X,float Y,float dx){ float y=PYv(Y); return V3{s*XC(y)+dx,y,RZ(X)}; };
  auto foot=[&](V3 p,V3 q,float w0,float t0,float w1,float t1){ bar(mech,p,q,w0,t0,w1,t1); };
  auto pad=[&](vector<pair<float,float>> P,float dx,float wid){ vector<V3> O; for(auto&q:P) O.push_back(F(q.first,q.second,dx)); slab(mech,O,{1,0,0},wid); };
  // toe: one solid flat-soled wedge, wide enough to read as a foot from the front
  pad({{318,1672},{362,1638},{424,1650},{538,1708},{532,1720},{322,1720}},0.f,0.056f);
  // heel: solid wedge and curved arm
  pad({{52,1712},{96,1690},{138,1652},{178,1666},{170,1720},{56,1720}},0.f,0.046f);
  foot(F(150,1662,0),F(178,1600,0),0.028f,0.036f,0.026f,0.040f); foot(F(178,1600,0),A,0.026f,0.040f,0.034f,0.050f);
  foot(F(226,1475,0),A,0.046f,0.052f,0.054f,0.062f);                                    // ankle strut
  // instep: two link plates with a slot between them, cross pins
  for(int k=-1;k<=1;k+=2){ pad({{236,1546},{294,1540},{432,1652},{390,1692},{258,1610}},k*0.019f,0.018f); }
  for(float t:{0.35f,0.75f}){ V3 p=F(262,1562,0)*(1-t)+F(400,1662,0)*t; addCyl(mech,p+V3{-0.028f,0,0},p+V3{0.028f,0,0},0.0090f,0.0090f,10); }
  foot(F(72,1472,0),F(150,1525,0),0.008f,0.009f,0.009f,0.010f); foot(F(150,1525,0),F(185,1552,0),0.018f,0.020f,0.020f,0.024f);   // rear spur
  // side toes: low blocks joined to the main foot by short struts (no free-standing spikes)
  for(int k=-1;k<=1;k+=2){ pad({{268,1686},{312,1662},{382,1696},{392,1720},{270,1720}},k*0.044f,0.026f);
    foot(A+V3{k*0.020f,-0.012f,0.012f},F(318,1678,k*0.042f),0.024f,0.022f,0.022f,0.022f);
    addCyl(mech,A+V3{k*0.040f,0,0},A+V3{k*0.054f,0,0},0.026f,0.024f,28); addCyl(mech,A+V3{k*0.054f,0,0},A+V3{k*0.060f,0,0},0.014f,0.013f,20); }
}

static void buildPelvis(){
  // dark core of the hips
  ellipsoid(mech,{0,0.860f,-0.004f},{0.098f,0.098f,0.078f},0,0,40,28,0.8f);
  ellipsoid(mech,{0,0.935f,-0.010f},{0.098f,0.034f,0.070f},0,0,32,16,0.6f);
  auto zF=[&](float y){ return y>0.88f? 0.125f-(y-0.88f)*0.65f : 0.118f; };
  auto zB=[&](float y){ return y>0.89f? -0.105f+(y-0.89f)*0.25f : -0.100f+(0.89f-y)*0.10f; };
  auto FP=[&](vector<pair<float,float>> P,float dz,float t){ vector<V3> O; for(auto&q:P){ float y=PYv(q.second); O.push_back({FX(q.first),y,zF(y)+dz}); } slab(armor,O,{0,0,1},t); };
  auto BP=[&](vector<pair<float,float>> P,float dz,float t){ vector<V3> O; for(auto&q:P){ float y=PYv(q.second); O.push_back({BX(q.first),y,zB(y)+dz}); } slab(armor,O,{0,0,1},t); };
  // front: two arms of the V strap and the centre crotch plate
  FP({{286,48},{348,42},{452,196},{418,232}},-0.012f,0.024f);  FP({{662,48},{600,42},{496,196},{530,232}},-0.012f,0.024f);
  FP({{414,178},{536,178},{540,240},{515,300},{434,300},{410,240}},0.0f,0.030f);
  FP({{434,296},{515,296},{520,440},{492,455},{456,455},{430,440}},-0.004f,0.026f);
  // back: the Y plate and the vertebra stack above it
  BP({{258,128},{328,112},{470,258},{432,340}},0.0f,0.026f);  BP({{656,128},{590,112},{450,258},{492,340}},0.0f,0.026f);
  BP({{402,232},{518,232},{540,330},{505,448},{418,448},{382,330}},-0.006f,0.030f);
  BP({{388,36},{528,36},{505,92},{412,92}},0.004f,0.022f); BP({{386,102},{530,102},{506,160},{412,160}},0.0f,0.024f); BP({{404,168},{512,168},{494,226},{422,226}},-0.002f,0.024f);
  for(int s=-1;s<=1;s+=2){
    // white side frames of the pelvis (front and rear), traced from the side drawing
    auto SP=[&](vector<pair<float,float>> P,float x){ vector<V3> O; for(auto&q:P) O.push_back({s*x,PYv(q.second),RZ(q.first)}); slab(armor,O,{1,0,0},0.020f); };
    SP({{404,36},{446,62},{528,185},{486,200}},0.106f); SP({{486,196},{532,190},{522,300},{468,384},{452,330}},0.110f);
    SP({{190,118},{244,110},{180,210},{146,200}},0.108f); SP({{146,200},{182,206},{160,420},{112,380},{108,268}},0.112f);
    // top rim
    if(s>0) bar(armor,{-0.106f,0.970f,0.064f},{0.106f,0.970f,0.064f},0.022f,0.020f,0.022f,0.020f);   // closes the front of the rim
    bar(armor,{s*0.108f,0.968f,-0.082f},{s*0.100f,0.970f,0.062f},0.024f,0.022f,0.024f,0.022f);
    // twin pistons at the front top
    V3 a{s*(-FX(390)),PYv(70),0.085f}, b{s*(-FX(424)),PYv(150),0.100f}; addCyl(mech,a,b,0.0165f,0.0165f,20); addCyl(mech,b,b+(b-a)*0.45f,0.0085f,0.0085f,14); addCyl(mech,a+(b-a)*0.25f,a+(b-a)*0.40f,0.019f,0.019f,20);
    // cable mass between the pelvis and the thighs (front and back), with red lines
    cable(cblk,{{s*0.050f,0.900f,0.060f},{s*0.075f,0.840f,0.095f},{s*0.080f,0.770f,0.080f},{s*0.085f,0.700f,0.045f}},0.017f,{0.3f,0.7f},14);
    cable(cblk,{{s*0.090f,0.930f,0.040f},{s*0.115f,0.860f,0.080f},{s*0.110f,0.780f,0.080f},{s*0.105f,0.720f,0.060f}},0.014f,{0.4f},12);
    cable(cblk,{{s*0.040f,0.860f,0.070f},{s*0.055f,0.790f,0.070f},{s*0.090f,0.730f,0.055f},{s*0.120f,0.690f,0.030f}},0.013f,{0.6f},12);
    cable(cblk,{{s*0.055f,0.900f,-0.070f},{s*0.095f,0.840f,-0.080f},{s*0.095f,0.770f,-0.075f},{s*0.085f,0.690f,-0.050f}},0.019f,{0.25f,0.6f},14);
    cable(cblk,{{s*0.095f,0.905f,-0.050f},{s*0.125f,0.830f,-0.060f},{s*0.120f,0.750f,-0.070f},{s*0.115f,0.690f,-0.060f}},0.015f,{0.5f},12);
    cable(cred,{{s*0.060f,0.870f,0.082f},{s*0.090f,0.800f,0.095f},{s*0.095f,0.720f,0.066f}},0.0060f,{},8);
    cable(cred,{{s*0.050f,0.860f,-0.085f},{s*0.085f,0.800f,-0.095f},{s*0.070f,0.720f,-0.070f}},0.0065f,{},8);
  }
}

int main(int argc,char**argv){
  string out= argc>1? argv[1] : "output/leg.glb";
  armor.name="armor"; mech.name="mechanism"; cblk.name="cables_black"; cred.name="cables_red";
  loadProfile("work/profile.txt");
  buildPelvis(); buildLeg(1); buildLeg(-1);
  armor.computeNormals(); mech.computeNormals(); cblk.computeNormals(); cred.computeNormals();
  for(Mesh* m: {&armor,&mech,&cblk,&cred}){
    vector<uint32_t> ni; for(size_t i=0;i<m->idx.size();i+=3){ V3 a=m->pos[m->idx[i]],b=m->pos[m->idx[i+1]],c=m->pos[m->idx[i+2]]; if(len(cross(b-a,c-a))>1e-12f){ ni.push_back(m->idx[i]);ni.push_back(m->idx[i+1]);ni.push_back(m->idx[i+2]); } }
    m->idx=ni; }
  vector<MatDef> mats={{"armor_offwhite",0.80f,0.79f,0.76f,0.08f,0.55f},{"mechanism_black",0.0103f,0.0103f,0.0112f,0.4f,0.5f},{"cables_black_mat",0.0103f,0.0103f,0.0112f,0.4f,0.5f},{"cables_red_mat",0.195f,0.014f,0.014f,0.3f,0.55f}};
  vector<Mesh*> ms={&armor,&mech,&cblk,&cred};
  dumpMesh("work/mesh.bin",ms,mats);
  if(!writeGLB(out,ms,mats)){ fprintf(stderr,"cannot write %s\n",out.c_str()); return 1; }
  size_t tot=0; for(auto m:ms){ printf("%-14s verts=%zu tris=%zu\n",m->name.c_str(),m->pos.size(),m->triCount()); tot+=m->triCount(); }
  printf("total tris=%zu\n",tot); return 0;
}
