// C++ procedural torso (armor / mechanism / black+red cables) fitted to the 4-view silhouettes -> mesh dump + GLB
// Axes: +Y up, +Z front, +X = screen right in the front view. Origin: y=0 bottom cut, x=0 centre line, z=0 shoulder-joint depth.
#include "glb.h"
#include <cstdio>
#include <functional>
using namespace std;
static const float PI=(float)M_PI;
static float clampf(float v,float a,float b){return v<a?a:(v>b?b:v);}
static float sgnpow(float v,float p){ return (v<0?-1.f:1.f)*pow(fabs(v),p); }
static float lerpTab(const float*Y,const float*V,int n,float y){ if(y<=Y[0])return V[0]; for(int i=0;i+1<n;i++) if(y<=Y[i+1]){ float t=(y-Y[i])/(Y[i+1]-Y[i]); t=t*t*(3-2*t); return V[i]*(1-t)+V[i+1]*t;} return V[n-1]; }
// core loft tables (read off the silhouettes, see tools/fit_profile.py)
static const int NT=14;
static const float TY [NT]={0.00f,0.10f,0.25f,0.30f,0.36f,0.45f,0.55f,0.65f,0.75f,0.85f,0.90f,0.94f,0.98f,1.00f};
static const float THW[NT]={0.220f,0.212f,0.200f,0.190f,0.212f,0.280f,0.300f,0.300f,0.285f,0.285f,0.225f,0.110f,0.050f,0.025f};
static const float TZF[NT]={0.290f,0.285f,0.293f,0.288f,0.295f,0.305f,0.310f,0.290f,0.255f,0.175f,0.120f,0.050f,0.000f,0.000f};
static const float TZB[NT]={-0.080f,-0.080f,-0.068f,-0.115f,-0.200f,-0.220f,-0.220f,-0.220f,-0.230f,-0.220f,-0.190f,-0.130f,-0.060f,-0.020f};

static float HWf(float y); static float ZFf(float y); static float ZBf(float y);
static Mesh armor, mech, cblk, cred;
static const V3 DARKT{0.2f,0.2f,0.2f};
#include <map>
#include <string>
#include <algorithm>
#include <array>
static map<string,float> PRM;
static const bool BODY=getenv("BODY")!=nullptr;
static float P(const char*k,float d){ auto it=PRM.find(k); return it==PRM.end()?d:it->second; }
static void loadParams(const char*path){ FILE*f=fopen(path,"r"); if(!f) return; char k[64]; float v; while(fscanf(f,"%63s %f",k,&v)==2) PRM[k]=v; fclose(f); }
static float bandOff(const char*pre,float y){ static const float K[4]={0.05f,0.35f,0.60f,0.85f}; float v[4]; char b[32]; for(int i=0;i<4;i++){ snprintf(b,32,"%s%d",pre,i); v[i]=P(b,0.f);} if(y<=K[0])return v[0]; for(int i=0;i<3;i++) if(y<=K[i+1]){ float t=(y-K[i])/(K[i+1]-K[i]); return v[i]*(1-t)+v[i+1]*t;} return v[3]; }
static float HWf(float y){ return lerpTab(TY,THW,NT,y)+bandOff("dhw",y); }
static float ZFf(float y){ return lerpTab(TY,TZF,NT,y)+bandOff("dzf",y); }
static float ZBf(float y){ return lerpTab(TY,TZB,NT,y)+bandOff("dzb",y); }
static float smooth01(float t){ t=clampf(t,0,1); return t*t*(3-2*t); }
// Armour plate: a patch of the trunk loft (theta from the front, deg, +x side positive) between y0..y1, stood off the core by `lift`,
// edges rolled in (chamfer width `ch`) and closed to the core with a skirt so the plate reads as a slab with thickness.
static float TOPC=0.f;   // >0: 板の上端を中央で TOPC だけ下げる（胸板の上縁を全身図の斜めの線にする）
static void plate(Mesh&m,float y0,float y1,float t0,float t1,float lift,float ch,float n=3.0f,float tilt=0.f,int NAo=0,int NYo=0){
  int NY=NYo>0?NYo:10,NA=NAo>0?NAo:max(6,(int)((t1-t0)/6)); vector<vector<int>> g(NY+1,vector<int>(NA+1)); vector<vector<int>> sk;
  auto base=[&](float y,float thDeg){ float hw=HWf(y), zf=ZFf(y), zb=ZBf(y); float zc=(zf+zb)/2, rz=(zf-zb)/2; float th=thDeg*PI/180;
    return V3{hw*sgnpow(sin(th),2.f/n),y,zc+rz*sgnpow(cos(th),2.f/n)}; };
  auto pt=[&](float y,float thDeg,float off){ V3 b=base(y,thDeg); V3 dth=base(y,thDeg+0.5f)-base(y,thDeg-0.5f), dy=base(y+0.004f,thDeg)-base(y-0.004f,thDeg); V3 nrm=norm(cross(dth,dy));
    float zc=(ZFf(y)+ZBf(y))*0.5f; if(dot(nrm,V3{b.x,0,b.z-zc})<0) nrm=nrm*-1.f; return b+nrm*off; };
  size_t i0=m.idx.size();
  for(int j=0;j<=NY;j++) for(int i=0;i<=NA;i++){ float fy=(float)j/NY, fa=(float)i/NA; float th=t0+(t1-t0)*fa, yt=y1-TOPC*(1.f-smooth01(fabs(th)/62.f)); float y=y0+(yt-y0)*fy;
    float ey=min(fy,1-fy)*(y1-y0), ea=min(fa,1-fa)*(t1-t0)*0.0035f;   // edge distances in model units (1 deg ~ 0.0035)
    float e=min(ey,ea); float roll=smooth01(e/ch); float off=lift*(0.35f+0.65f*roll);
    g[j][i]=m.addV(pt(y,th+tilt*(fy-0.5f),off)); }
  for(int j=0;j<NY;j++) for(int i=0;i<NA;i++) m.quad(g[j][i],g[j+1][i],g[j+1][i+1],g[j][i+1]);
  // skirt: boundary -> core surface (off=0)
  auto skirt=[&](int j,int i,int j2,int i2){ float th=t0+(t1-t0)*i/(float)NA, th2=t0+(t1-t0)*i2/(float)NA; auto Y=[&](int jj,float tt){ float yt=y1-TOPC*(1.f-smooth01(fabs(tt)/62.f)); return y0+(yt-y0)*jj/(float)NY; }; float y=Y(j,th), y2=Y(j2,th2);
    int a=g[j][i],b=g[j2][i2]; int c=m.addV(pt(y2,th2,-0.004f)),d=m.addV(pt(y,th,-0.004f)); m.quad(a,b,c,d); };
  for(int i=0;i<NA;i++){ skirt(0,i+1,0,i); skirt(NY,i,NY,i+1); }
  for(int j=0;j<NY;j++){ skirt(j,0,j+1,0); skirt(j+1,NA,j,NA); }
  // orientation: majority of the patch quads must face away from the trunk axis
  double sc=0; for(size_t k=i0;k<m.idx.size();k+=3){ V3 a=m.pos[m.idx[k]],b=m.pos[m.idx[k+1]],c=m.pos[m.idx[k+2]]; V3 n=cross(b-a,c-a); V3 cen=(a+b+c)*(1.f/3); sc+=dot(n,V3{cen.x,0,cen.z-0.0f}); }
  if(sc<0) for(size_t k=i0;k<m.idx.size();k+=3) swap(m.idx[k+1],m.idx[k+2]);
  if(false&&NAo>0){ vector<uint32_t> ni; for(size_t k=i0;k<m.idx.size();k+=3) for(int q=0;q<3;q++){ int o=m.idx[k+q]; ni.push_back(m.addV(m.pos[o],m.col[o])); } m.idx.resize(i0); for(auto q:ni) m.idx.push_back(q); }   // facets: flat normals
}
// 2方向の輪郭（胴の四面図の px）から角ばった塊を作る：y ごとに、奥行き z は右側面図、横 |x| は背面図か正面図から取る
typedef vector<array<float,2>> Poly;
static bool cutY(const Poly&P,bool isX,float cx,float sg,float Y,float&lo,float&hi){ lo=1e9f; hi=-1e9f;
  for(size_t i=0;i<P.size();i++){ auto a=P[i],b=P[(i+1)%P.size()]; if((a[1]-Y)*(b[1]-Y)>0||a[1]==b[1]) continue; float X=a[0]+(b[0]-a[0])*(Y-a[1])/(b[1]-a[1]); float v=sg*(X-cx)/470.f; lo=min(lo,v); hi=max(hi,v); }
  return hi>=lo; }
static void hull(Mesh&m,int s,const Poly&SIDE,const Poly&FB,bool back,float n=5.f,float dome=0.f){
  float a0=1e9f,a1=-1e9f,b0=1e9f,b1=-1e9f; for(auto&p:SIDE){ a0=min(a0,p[1]); a1=max(a1,p[1]); } for(auto&p:FB){ b0=min(b0,p[1]); b1=max(b1,p[1]); }
  float Y0=max(a0,b0)+1.5f, Y1=min(a1,b1)-1.5f; const int NY=22,S=28; vector<vector<V3>> R;
  for(int j=0;j<=NY;j++){ float Y=Y0+(Y1-Y0)*j/(float)NY, z0,z1,x0,x1; if(!cutY(SIDE,false,1015.f,1.f,Y,z0,z1)||!cutY(FB,true,back?1686.f:418.f,back?-1.f:-1.f,Y,x0,x1)) continue;
    float y=(701.f-Y)/470.f, cx=(x0+x1)/2, hx=(x1-x0)/2, cz=(z0+z1)/2, hz=(z1-z0)/2; vector<V3> r;
    for(int i=0;i<S;i++){ float a=2*PI*(i+0.5f)/S; r.push_back({s*(cx+hx*sgnpow(cos(a),2.f/n)),y,cz+hz*sgnpow(sin(a),2.f/n)}); } R.push_back(r); }
  if(dome>0){   // 上端を丸く閉じる（平らな切り口にしない）
    vector<V3> top=R[0]; V3 c{0,0,0}; for(auto&q:top) c=c+q; c=c*(1.f/S);
    for(int k=1;k<=5;k++){ float a=k/6.f*PI/2, sc=cos(a); vector<V3> r; for(auto&q:top) r.push_back({c.x+(q.x-c.x)*sc,c.y+dome*sin(a),c.z+(q.z-c.z)*sc}); R.insert(R.begin(),r); } }
  if(R.front()[0].y>R.back()[0].y) reverse(R.begin(),R.end());
  size_t i0=m.idx.size();
  auto tri=[&](V3 a,V3 b,V3 c){ m.tri(m.addV(a),m.addV(b),m.addV(c)); };   // 面ごとに頂点を分けて平らな法線にする
  for(size_t j=0;j+1<R.size();j++) for(int i=0;i<S;i++){ int k=(i+1)%S; int a=m.addV(R[j][i]),b=m.addV(R[j][k]),c=m.addV(R[j+1][k]),d=m.addV(R[j+1][i]); m.quad(a,b,c,d); }
  for(int e=0;e<2;e++){ auto&r=R[e?R.size()-1:0]; V3 c{0,0,0}; for(auto&q:r) c=c+q; c=c*(1.f/S); for(int i=0;i<S;i++){ int k=(i+1)%S; if(e) tri(c,r[k],r[i]); else tri(c,r[i],r[k]); } }
  V3 o=R[R.size()/2][0]; double v=0; for(size_t q=i0;q<m.idx.size();q+=3){ V3 a=m.pos[m.idx[q]]-o,b=m.pos[m.idx[q+1]]-o,c=m.pos[m.idx[q+2]]-o; v+=dot(a,cross(b,c)); }
  if(v<0) for(size_t q=i0;q<m.idx.size();q+=3) swap(m.idx[q+1],m.idx[q+2]);
}
static void loft(Mesh&m,float y0,float y1,float step,float kx,float kz,float n,int S){
  vector<vector<int>> ring; vector<float> ys; for(float y=y0;y<y1+1e-4f;y+=step) ys.push_back(min(y,y1));
  for(float y:ys){ float hw=HWf(y)*kx, zf=ZFf(y), zb=ZBf(y); float zc=(zf+zb)/2, rz=(zf-zb)/2*kz; vector<int> r;
    for(int i=0;i<S;i++){ float a=2*PI*i/S; r.push_back(m.addV({hw*sgnpow(cos(a),2.f/n),y,zc-rz*sgnpow(sin(a),2.f/n)})); } ring.push_back(r); }
  for(size_t i=0;i+1<ring.size();i++) for(int k=0;k<S;k++){ int k2=(k+1)%S; m.quad(ring[i][k],ring[i][k2],ring[i+1][k2],ring[i+1][k]); }
  for(int e=0;e<2;e++){ auto&r=ring[e?ring.size()-1:0]; V3 c{0,0,0}; for(int i:r) c=c+m.pos[i]; c=c*(1.f/S); int ci=m.addV(c); for(int i=0;i<S;i++){ int j=(i+1)%S; if(e==0) m.tri(ci,r[j],r[i]); else m.tri(ci,r[i],r[j]); } }
}
// ellipsoid with radii r, rotated about Z (roll) then X (pitch)
static void ellipsoid(Mesh&m,V3 c,V3 r,float rollDeg,float pitchDeg,int NU,int NV,float e=1.f,bool flat=false){
  float cr=cos(rollDeg*PI/180),sr=sin(rollDeg*PI/180),cp=cos(pitchDeg*PI/180),sp=sin(pitchDeg*PI/180);
  vector<vector<int>> g; int top=-1,bot=-1;
  auto place=[&](V3 p){ V3 q{p.x*cr-p.y*sr,p.x*sr+p.y*cr,p.z}; V3 w{q.x,q.y*cp-q.z*sp,q.y*sp+q.z*cp}; return c+w; };
  size_t i0=m.idx.size();
  top=m.addV(place({0,r.y,0})); bot=m.addV(place({0,-r.y,0}));
  auto SP=[&](float v){ return sgnpow(v,e); };
  for(int v=1;v<NV;v++){ float t=PI*v/NV; vector<int> row; for(int u=0;u<NU;u++){ float a=2*PI*u/NU; row.push_back(m.addV(place({r.x*SP(sin(t))*SP(cos(a)),r.y*SP(cos(t)),r.z*SP(sin(t))*SP(sin(a))}))); } g.push_back(row); }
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
  const V3 DK{0.2f,0.2f,0.2f}, GR=BODY?V3{1,1,1}:V3{0.7f,0.7f,0.7f}, GD=BODY?V3{1,1,1}:V3{0.64f,0.64f,0.64f};   // DK = dark bore, GR = grey barrel metal (both baked as flat colours; only the mouth ring takes the painting)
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

int main(int argc,char**argv){
  string out= argc>1? argv[1] : "output/torso.glb";
  armor.name="armor"; mech.name="mechanism"; cblk.name="cables_black"; cred.name="cables_red";
  // --- core: one lofted trunk (chest / abdomen / waist); superellipse sections
  loadParams("work/params.txt");
  // --- dark inner core (mechanism): the trunk loft, slightly smaller than the silhouette tables, so gaps between plates read as dark machinery
  loft(mech,0.0f,0.975f,0.01f,0.94f,0.95f,3.0f,56);
  // --- armour plates: separate chamfered slabs standing proud of the core (chest pecs, abdomen segments, back plates, flank strips)
  const float L=0.020f,C=0.028f;
  TOPC=BODY?0.075f:0.f; plate(armor,0.50f,BODY?0.755f:0.80f, 3.f, 74.f,L,C,3.f,0.f,12,8); plate(armor,0.50f,BODY?0.755f:0.80f,-74.f,-3.f,L,C,3.f,0.f,12,8); TOPC=0.f;      // pectorals
  plate(armor,0.385f,0.492f,-40.f,40.f,0.016f,0.020f,4.5f,0.f,10,4); plate(armor,0.272f,0.372f,-35.f,35.f,0.016f,0.020f,4.5f,0.f,10,4);            // abdomen segments
  plate(armor,0.150f,0.258f,-31.f,31.f,0.016f,0.020f,4.5f,0.f,10,4); plate(armor,0.020f,0.138f,-27.f,27.f,0.016f,0.020f,4.5f,0.f,10,4);
  plate(armor,0.45f,0.80f,163.f,197.f,L,C,3.f,0.f,3,5);                                                       // back centre plate
  plate(armor,0.50f,0.78f,112.f,158.f,L,C,3.f,0.f,4,5); plate(armor,0.50f,0.78f,202.f,248.f,L,C,3.f,0.f,4,5);             // shoulder-blade plates
  plate(armor,0.020f,0.125f,136.f,224.f,0.026f,0.028f);                                                    // pelvic chevron (back)
  plate(armor,0.26f,0.42f,64.f,102.f,0.014f,0.02f); plate(armor,0.26f,0.42f,-102.f,-64.f,0.014f,0.02f);   // flank strips
  // --- shoulders: boxy domed pauldrons (superellipsoids), tilted outward
  for(int s=-1;s<=1;s+=2){
    const char*sd= s>0?"R":"L"; auto K=[&](const char*k){ return string(k)+sd; };
    if(!BODY){ ellipsoid(armor,{s*P(K("pcx").c_str(),0.365f),P(K("pcy").c_str(),0.685f),P(K("pcz").c_str(),-0.01f)},{P(K("prx").c_str(),0.128f),P(K("pry").c_str(),0.170f),P(K("prz").c_str(),0.150f)},-s*14.f,0.f,28,18,0.56f,false);
    ellipsoid(armor,{s*P(K("bcx").c_str(),0.185f),P(K("bcy").c_str(),0.800f),P(K("bcz").c_str(),-0.235f)},{P(K("brx").c_str(),0.150f)*(BODY?0.90f:1.f),P(K("bry").c_str(),0.120f)*(BODY?0.90f:1.f),P(K("brz").c_str(),0.105f)*(BODY?0.92f:1.f)},-s*8.f,0.f,24,16,0.58f,false);
    ellipsoid(armor,{s*0.200f,0.600f,-0.270f},{BODY?0.105f:0.120f,BODY?0.098f:0.110f,0.070f},-s*6.f,0.f,20,12,0.6f,false);
    }
    ellipsoid(armor,{s*0.165f,0.875f,-0.07f},{0.115f,0.060f,0.130f},-s*22.f,0.f,20,10,0.62f,false);
  }
  if(BODY) for(int s=-1;s<=1;s+=2){   // 肩と背中ユニット：胴の四面図の輪郭をなぞって作る
    // 肩アーマー（側面／正面）
    hull(armor,s,{{948,342},{958,322},{975,310},{1004,304},{1030,309},{1050,322},{1064,340},{1070,400},{1055,422},{1035,440},{1005,442},{985,430},{960,400},{945,375},{946,350}},
                 {{226,312},{240,316},{280,307},{289,324},{302,350},{292,366},{288,384},{266,396},{246,404},{226,418},{212,446},{202,450},{192,432},{187,404},{187,380},{194,360},{204,346}},false,2.4f);
    // 上の噴射ポッド（側面／背面）
    hull(armor,s,{{872,274},{937,267},{946,294},{945,325},{935,348},{905,368},{865,355},{859,347},{862,297}},
                 {{1597,270},{1620,268},{1635,292},{1641,322},{1640,357},{1630,370},{1597,371},{1576,355},{1574,310},{1584,287}},true,5.f);
    // 肩甲板
    hull(armor,s,{{891,372},{915,369},{924,390},{928,422},{910,450},{890,425},{888,390}},
                 {{1581,370},{1629,377},{1637,400},{1635,420},{1616,447},{1576,425},{1572,410}},true,6.f);
    // 外側の下の板
    hull(armor,s,{{871,357},{890,367},{889,415},{905,447},{912,462},{895,467},{869,422},{867,405}},
                 {{1575,360},{1592,366},{1600,420},{1602,446},{1597,472},{1590,485},{1562,480},{1560,472}},true,6.f);
    // 下の噴射口の覆い
    hull(armor,s,{{910,454},{950,487},{940,512},{930,520},{892,490},{902,465}},
                 {{1622,445},{1642,450},{1656,477},{1652,507},{1642,512},{1597,492},{1607,470}},true,4.f);
    // 肩の関節（腕の上端の切り口を隠す）
    ellipsoid(mech,{s*0.376f,0.588f,-0.082f},{0.086f,0.058f,0.096f},-s*18.f,0.f,20,12,0.85f,false);
    addCyl(mech,{s*0.270f,0.640f,-0.015f},{s*0.378f,0.598f,-0.082f},0.050f,0.062f,16);
    // 肩の取っ手
    V3 h[4]={{s*0.418f,0.779f,-0.048f},{s*0.428f,0.822f,-0.036f},{s*0.428f,0.822f,0.028f},{s*0.418f,0.774f,0.042f}};
    for(int k=0;k<3;k++) addCyl(mech,h[k],h[k+1],0.008f,0.008f,8);
  }
  // --- mechanism: neck holder (black collar), thrusters, spine nodes, hip block
  addCyl(mech,{0,0.86f,-0.05f},{0,0.95f,-0.05f},0.115f,0.090f,32);
  for(int s=-1;s<=1;s+=2){
    if(BODY) thruster(mech,{s*0.172f,0.795f,-0.288f},{0,0,-1},0.046f,0.078f,28,0.007f,0.026f,false,true); else thruster(mech,{s*0.185f,0.800f,-0.250f},{0,0.01f,-1},0.066f,0.140f,28,0.016f,0.05f,false,true);                    // upper-back thruster (grey)
    if(!BODY) thruster(mech,{s*0.375f,0.535f,-0.120f},{0,0,1},0.050f,0.135f,24,0.014f,0.03f);   // lower side thruster: short stub under the pauldron, mouth facing front (black ring in the front view)
    if(BODY) thruster(mech,{s*0.138f,0.420f,-0.198f},{s*0.20f,-0.80f,-0.56f},0.038f,0.096f,28,0.006f,0.022f,false,false); else thruster(mech,{s*0.170f,0.492f,-0.215f},{0,-0.085f,-0.090f},0.060f,0.115f,28,0.016f,0.03f,false,false);   // lower back thruster (grey, back-down)
  }
  for(int k=0;k<7;k++){ float y=0.13f+0.055f*k; float zz=ZBf(y)+0.008f; float hw=(k%2==0)?0.078f:0.058f; addBoxAA(mech,{0,y,zz-0.004f},{hw,0.022f,0.040f}); }   // vertebra plates (back, centre)
  // --- black cables: gaps between plates (front abdomen diagonals, sides, waist loops, neck->chest bundles)
  if(BODY){
    for(int s=-1;s<=1;s+=2){
      // ピストン（銀の筒＋黒いロッド）。全身図の正面で測った位置。絵をそのまま焼けるよう mechanism に入れる
      V3 T0{s*0.180f,0.370f,0.262f}, M0{s*0.150f,0.308f,0.280f}, M1{s*0.108f,0.224f,0.292f}, B0{s*0.058f,0.128f,0.292f};
      addCyl(mech,T0,M0,0.011f,0.011f,12); addCyl(mech,M0,M1,0.019f,0.019f,16); addCyl(mech,M1,B0,0.012f,0.012f,12);
      for(float f:{0.0f,0.5f,0.92f}){ V3 c=M0+(M1-M0)*f; addCyl(mech,c,c+(M1-M0)*0.08f,0.022f,0.022f,16); }
      cable(cblk,{{s*0.085f,0.90f,0.060f},{s*0.200f,0.78f,0.120f},{s*0.290f,0.63f,0.135f},{s*0.280f,0.52f,0.150f}},0.026f,{0.40f,0.75f},10,0.02f,1.3f,0.007f);
      // 脇の細い配線の束（太い管の代わり）
      for(int i=0;i<4;i++){ float o=0.017f*i; cable(cblk,{{s*(0.262f-o),0.470f,0.150f+o},{s*(0.205f-o*0.6f),0.350f,0.170f+o*1.4f},{s*(0.200f-o),0.220f,0.130f+o*1.5f},{s*(0.170f-o),0.090f,0.110f+o*1.2f}},0.011f,{},8); }
      cable(cblk,{{s*0.150f,0.45f,-0.205f},{s*0.180f,0.34f,-0.140f},{s*0.185f,0.20f,-0.085f},{s*0.165f,0.05f,-0.065f}},0.017f,{0.5f},10,0.02f,1.25f,0.005f);
      cable(cblk,{{s*0.060f,0.20f,-0.095f},{s*0.120f,0.12f,-0.110f},{s*0.080f,0.04f,-0.100f}},0.030f,{},10);
    }
  } else
  for(int s=-1;s<=1;s+=2){
    cable(cblk,{{s*0.305f,0.545f,0.150f},{s*0.262f,0.450f,0.222f},{s*0.205f,0.320f,0.272f},{s*0.158f,0.190f,0.290f},{s*0.118f,0.070f,0.298f}},0.036f,{0.18f,0.40f,0.62f,0.84f},14,0.018f,1.34f,0.009f);
    cable(cblk,{{s*0.130f,0.46f,0.275f},{s*0.115f,0.34f,0.300f},{s*0.100f,0.22f,0.312f},{s*0.090f,0.10f,0.312f}},0.024f,{0.3f,0.65f},10,0.02f,1.3f,0.007f);
    cable(cblk,{{s*0.085f,0.90f,0.060f},{s*0.200f,0.78f,0.120f},{s*0.290f,0.63f,0.135f},{s*0.280f,0.52f,0.150f}},0.026f,{0.40f,0.75f},10,0.02f,1.3f,0.007f);
    cable(cblk,{{s*0.150f,0.45f,-0.215f},{s*0.200f,0.34f,-0.150f},{s*0.215f,0.18f,-0.085f},{s*0.190f,0.04f,-0.070f}},0.034f,{0.5f},12,0.02f,1.25f,0.009f);
    cable(cblk,{{s*0.060f,0.20f,-0.095f},{s*0.120f,0.12f,-0.110f},{s*0.080f,0.04f,-0.100f}},0.030f,{},10);
  }
  // --- waist swirl: concentric loops of thick black pipe on each flank (seen in the side view and beside the hip plates in the front view)
  for(int s=-1;s<=1;s+=2){
    for(int ri=0;ri<(BODY?0:4);ri++){ float R=0.036f+0.024f*ri, x=s*(0.206f+0.007f*ri), z0=0.100f, y0=0.122f; vector<V3> cp; float a0=-210.f+18.f*ri, a1=60.f+10.f*ri;
      for(int k=0;k<=9;k++){ float a=(a0+(a1-a0)*k/9.f)*PI/180.f; cp.push_back({x,y0+R*sin(a),z0+R*cos(a)}); }
      cable(cblk,cp,0.0205f,{0.35f,0.7f},10,0.015f,1.2f,0.006f); }
    cable(cred,{{s*0.2f,0.215f,0.050f},{s*0.216f,0.150f,0.020f},{s*0.222f,0.080f,0.060f},{s*0.214f,0.060f,0.140f}},0.0065f,{},8);
  }
  // --- red cables (thin, one per side beside the abdomen + one on the back)
  for(int s=-1;s<=1;s+=2){
    cable(cred,{{s*0.228f,0.47f,0.225f},{s*0.188f,0.34f,0.272f},{s*0.150f,0.20f,0.295f}},0.0105f,{},8);
    if(!BODY) cable(cred,{{s*0.335f,0.545f,0.165f},{s*0.292f,0.450f,0.232f},{s*0.232f,0.320f,0.282f},{s*0.184f,0.190f,0.298f},{s*0.145f,0.075f,0.304f}},0.0115f,{},8);   // red line riding the flank pipe
    cable(cred,{{s*0.095f,0.30f,-0.130f},{s*0.140f,0.18f,-0.100f},{s*0.120f,0.06f,-0.090f}},0.008f,{},8);
  }
  for(int s=-1;s<=1;s+=2){   // red lines along the neck->chest pipes and beside the spine (as in the reference)
    cable(cred,{{s*0.105f,0.835f,0.065f},{s*0.205f,0.735f,0.125f},{s*0.300f,0.645f,0.140f}},0.0100f,{},8);
    cable(cred,{{s*0.140f,0.440f,-0.205f},{s*0.150f,0.320f,-0.150f},{s*0.145f,0.200f,-0.100f}},0.0100f,{},8);
  }
  if(BODY) for(Mesh* m: {&armor,&mech,&cblk,&cred}) for(auto&p:m->pos) if(p.y<0.26f) p.x*=1.f-0.16f*(0.26f-p.y)/0.26f;   // 腰の下は全身図より広いので詰める
  if(BODY) for(int s=-1;s<=1;s+=2){   // 腰の白い斜めの帯（全身図：脇腹の後ろ寄りから股板へ）
    V3 P[5]={{s*0.052f,0.050f,0.318f},{s*0.108f,0.120f,0.318f},{s*0.168f,0.200f,0.292f},{s*0.214f,0.255f,0.222f},{s*0.232f,0.290f,0.110f}};
    V3 N[5]={{s*0.15f,0,1},{s*0.3f,0,1},{s*0.55f,0,0.85f},{s*0.85f,0,0.55f},{(float)s,0,0.1f}};
    size_t i0=armor.idx.size(); vector<array<int,4>> R;
    for(int k=0;k<5;k++){ V3 T=norm(P[min(k+1,4)]-P[max(k-1,0)]), n=norm(N[k]), w=norm(cross(T,n))*0.020f, h=n*0.008f;
      R.push_back({armor.addV(P[k]-w-h),armor.addV(P[k]+w-h),armor.addV(P[k]+w+h),armor.addV(P[k]-w+h)}); }
    for(int k=0;k<4;k++) for(int e=0;e<4;e++){ int f=(e+1)%4; armor.quad(R[k][e],R[k][f],R[k+1][f],R[k+1][e]); }
    armor.quad(R[0][0],R[0][3],R[0][2],R[0][1]); armor.quad(R[4][0],R[4][1],R[4][2],R[4][3]);
    double v=0; for(size_t q=i0;q<armor.idx.size();q+=3){ V3 a=armor.pos[armor.idx[q]]-P[2],b=armor.pos[armor.idx[q+1]]-P[2],c=armor.pos[armor.idx[q+2]]-P[2]; v+=dot(a,cross(b,c)); }
    if(v<0) for(size_t q=i0;q<armor.idx.size();q+=3) swap(armor.idx[q+1],armor.idx[q+2]); }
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
