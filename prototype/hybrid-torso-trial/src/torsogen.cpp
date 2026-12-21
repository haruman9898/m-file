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

static Mesh armor, mech, cblk, cred;
static void loft(Mesh&m,float y0,float y1,float step,float kx,float kz,float n,int S){
  vector<vector<int>> ring; vector<float> ys; for(float y=y0;y<y1+1e-4f;y+=step) ys.push_back(min(y,y1));
  for(float y:ys){ float hw=lerpTab(TY,THW,NT,y)*kx, zf=lerpTab(TY,TZF,NT,y), zb=lerpTab(TY,TZB,NT,y); float zc=(zf+zb)/2, rz=(zf-zb)/2*kz; vector<int> r;
    for(int i=0;i<S;i++){ float a=2*PI*i/S; r.push_back(m.addV({hw*sgnpow(cos(a),2.f/n),y,zc-rz*sgnpow(sin(a),2.f/n)})); } ring.push_back(r); }
  for(size_t i=0;i+1<ring.size();i++) for(int k=0;k<S;k++){ int k2=(k+1)%S; m.quad(ring[i][k],ring[i][k2],ring[i+1][k2],ring[i+1][k]); }
  for(int e=0;e<2;e++){ auto&r=ring[e?ring.size()-1:0]; V3 c{0,0,0}; for(int i:r) c=c+m.pos[i]; c=c*(1.f/S); int ci=m.addV(c); for(int i=0;i<S;i++){ int j=(i+1)%S; if(e==0) m.tri(ci,r[j],r[i]); else m.tri(ci,r[i],r[j]); } }
}
// ellipsoid with radii r, rotated about Z (roll) then X (pitch)
static void ellipsoid(Mesh&m,V3 c,V3 r,float rollDeg,float pitchDeg,int NU,int NV){
  float cr=cos(rollDeg*PI/180),sr=sin(rollDeg*PI/180),cp=cos(pitchDeg*PI/180),sp=sin(pitchDeg*PI/180);
  vector<vector<int>> g; int top=-1,bot=-1;
  auto place=[&](V3 p){ V3 q{p.x*cr-p.y*sr,p.x*sr+p.y*cr,p.z}; V3 w{q.x,q.y*cp-q.z*sp,q.y*sp+q.z*cp}; return c+w; };
  size_t i0=m.idx.size();
  top=m.addV(place({0,r.y,0})); bot=m.addV(place({0,-r.y,0}));
  for(int v=1;v<NV;v++){ float t=PI*v/NV; vector<int> row; for(int u=0;u<NU;u++){ float a=2*PI*u/NU; row.push_back(m.addV(place({r.x*sin(t)*cos(a),r.y*cos(t),r.z*sin(t)*sin(a)}))); } g.push_back(row); }
  for(int u=0;u<NU;u++){ int w=(u+1)%NU; m.tri(top,g[0][w],g[0][u]); m.tri(bot,g[NV-2][u],g[NV-2][w]); }
  for(int v=0;v+1<NV-1;v++) for(int u=0;u<NU;u++){ int w=(u+1)%NU; m.quad(g[v][u],g[v][w],g[v+1][w],g[v+1][u]); }
  // orientation by signed volume
  double vol=0; for(size_t i=i0;i<m.idx.size();i+=3){ V3 a=m.pos[m.idx[i]],b=m.pos[m.idx[i+1]],d=m.pos[m.idx[i+2]]; vol+=dot(a,cross(b,d)); }
  if(vol<0) for(size_t i=i0;i<m.idx.size();i+=3) swap(m.idx[i+1],m.idx[i+2]);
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
static void dumpMesh(const string&path,vector<Mesh*>&ms,vector<MatDef>&mats){
  FILE*f=fopen(path.c_str(),"wb"); int n=ms.size(); fwrite(&n,4,1,f);
  for(int i=0;i<n;i++){ Mesh&m=*ms[i]; char nm[32]={0}; snprintf(nm,32,"%s",m.name.c_str()); fwrite(nm,32,1,f); int nv=m.pos.size(),nt=m.idx.size()/3; fwrite(&nv,4,1,f);fwrite(&nt,4,1,f);
    float c[3]={mats[i].r,mats[i].g,mats[i].b}; fwrite(c,12,1,f); fwrite(&mats[i].metal,4,1,f); fwrite(&mats[i].rough,4,1,f); int ht=0; fwrite(&ht,4,1,f);
    fwrite(m.pos.data(),12,nv,f);fwrite(m.nrm.data(),12,nv,f);fwrite(m.col.data(),12,nv,f);fwrite(m.uv.data(),8,nv,f); fwrite(m.idx.data(),12,nt,f);} fclose(f); }

int main(int argc,char**argv){
  string out= argc>1? argv[1] : "output/torso.glb";
  armor.name="armor"; mech.name="mechanism"; cblk.name="cables_black"; cred.name="cables_red";
  // --- core: one lofted trunk (chest / abdomen / waist); superellipse sections
  loft(armor,0.0f,1.0f,0.01f,1.0f,1.0f,3.0f,56);
  // --- shoulders: big domed pauldrons (front view: x +-0.37, y 0.69), tilted outward
  for(int s=-1;s<=1;s+=2){
    ellipsoid(armor,{s*0.365f,0.685f,-0.01f},{0.128f,0.170f,0.150f},-s*14.f,0.f,36,24);
    // upper-back shoulder-blade shell (white box behind the shoulder in the side view)
    ellipsoid(armor,{s*0.185f,0.800f,-0.235f},{0.150f,0.120f,0.105f},-s*8.f,0.f,32,20);
    ellipsoid(armor,{s*0.200f,0.600f,-0.270f},{0.120f,0.110f,0.070f},-s*6.f,0.f,28,16);   // back plate hanging below the shoulder blade
    // trapezius shells at the neck base
    ellipsoid(armor,{s*0.165f,0.875f,-0.07f},{0.115f,0.060f,0.130f},-s*22.f,0.f,28,14);
  }
  // --- mechanism: neck holder (black collar), thrusters, spine nodes, hip block
  addCyl(mech,{0,0.86f,-0.05f},{0,0.95f,-0.05f},0.115f,0.090f,32);
  for(int s=-1;s<=1;s+=2){
    addCyl(mech,{s*0.185f,0.800f,-0.255f},{s*0.185f,0.805f,-0.385f},0.070f,0.068f,24);   // upper-back thruster (grey)
    addCyl(mech,{s*0.375f,0.532f,-0.285f},{s*0.375f,0.532f,-0.005f},0.048f,0.048f,24);    // lower side thruster (black ring seen from the front)
    addCyl(mech,{s*0.115f,0.455f,-0.245f},{s*0.115f,0.440f,-0.300f},0.040f,0.040f,16);   // small back cylinders
  }
  for(int k=0;k<5;k++){ float y=0.40f+0.055f*k; float zz=lerpTab(TY,TZB,NT,y)+0.004f; addBoxAA(mech,{0,y,zz},{0.045f,0.022f,0.030f}); }   // spine nodes (back, centre)
  // --- black cables: gaps between plates (front abdomen diagonals, sides, waist loops, neck->chest bundles)
  for(int s=-1;s<=1;s+=2){
    cable(cblk,{{s*0.250f,0.45f,0.215f},{s*0.210f,0.34f,0.262f},{s*0.170f,0.22f,0.285f},{s*0.130f,0.10f,0.292f}},0.030f,{0.30f,0.62f},12,0.02f,1.25f,0.008f);
    cable(cblk,{{s*0.085f,0.90f,0.060f},{s*0.200f,0.78f,0.120f},{s*0.290f,0.63f,0.135f},{s*0.280f,0.52f,0.150f}},0.026f,{0.40f,0.75f},10,0.02f,1.3f,0.007f);
    cable(cblk,{{s*0.150f,0.45f,-0.215f},{s*0.200f,0.34f,-0.150f},{s*0.215f,0.18f,-0.085f},{s*0.190f,0.04f,-0.070f}},0.034f,{0.5f},12,0.02f,1.25f,0.009f);
    cable(cblk,{{s*0.060f,0.20f,-0.095f},{s*0.120f,0.12f,-0.110f},{s*0.080f,0.04f,-0.100f}},0.030f,{},10);
  }
  // --- red cables (thin, one per side beside the abdomen + one on the back)
  for(int s=-1;s<=1;s+=2){
    cable(cred,{{s*0.228f,0.47f,0.225f},{s*0.188f,0.34f,0.272f},{s*0.150f,0.20f,0.295f}},0.0085f,{},8);
    cable(cred,{{s*0.095f,0.30f,-0.130f},{s*0.140f,0.18f,-0.100f},{s*0.120f,0.06f,-0.090f}},0.008f,{},8);
  }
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
