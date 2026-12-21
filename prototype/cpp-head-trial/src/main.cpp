// C++ procedural generator: sci-fi robot head (armor / mechanism / black+red cables) -> GLB
// Axes: +Y up, +Z front, +X = screen right in front view. Origin = under chin centre.
#include "glb.h"
#include <cstdio>
#include <functional>
using namespace std;
static const float PI=(float)M_PI;
static float clampf(float v,float a,float b){return v<a?a:(v>b?b:v);}
static float smooth(float t){t=clampf(t,0,1);return t*t*(3-2*t);}
static float sgnpow(float v,float p){ return (v<0?-1.f:1.f)*pow(fabs(v),p); }

// ---------- value noise (for dirt) ----------
static float hash3(int x,int y,int z){ unsigned h=x*374761393u+y*668265263u+z*2147483647u; h=(h^(h>>13))*1274126177u; h^=h>>16; return (h&0xffff)/65535.f; }
static float vnoise(V3 p){ int xi=(int)floor(p.x),yi=(int)floor(p.y),zi=(int)floor(p.z); float fx=smooth(p.x-xi),fy=smooth(p.y-yi),fz=smooth(p.z-zi); float r=0;
  for(int a=0;a<2;a++)for(int b=0;b<2;b++)for(int c=0;c<2;c++){ float w=(a?fx:1-fx)*(b?fy:1-fy)*(c?fz:1-fz); r+=w*hash3(xi+a,yi+b,zi+c);} return r; }

// ---------- shell profile tables ----------
struct Tab { vector<float> y,v; };
static vector<float> dense(const Tab& t,int N,float y1,int blur){
  vector<float> o(N+1);
  for(int i=0;i<=N;i++){ float y=y1*i/N; size_t k=0; while(k+2<t.y.size() && t.y[k+1]<y) k++;
    float f=(y-t.y[k])/(t.y[k+1]-t.y[k]); f=clampf(f,0,1); o[i]=t.v[k]*(1-f)+t.v[k+1]*f; }
  vector<float> b(o);
  for(int i=0;i<=N;i++){ float s=0; int c=0; for(int j=-blur;j<=blur;j++){ int q=min(N,max(0,i+j)); s+=o[q]; c++; } b[i]=s/c; }
  return b;
}
static const float YTOP=0.735f;
static const int DN=500;
struct Profile {
  vector<float> W,ZF,ZB,NN;
  Profile(){
    Tab w{{0,.05,.10,.20,.30,.40,.50,.60,.68,.71,.73,YTOP},{.085,.12,.155,.195,.225,.24,.245,.228,.17,.12,.05,0}};
    Tab zf{{0,.05,.10,.20,.30,.40,.50,.60,.68,.71,.73,YTOP},{0,.015,.03,.065,.09,.10,.08,-.01,-.15,-.24,-.30,-.34}};
    Tab zb{{0,.05,.10,.20,.30,.40,.46,.50,.60,.68,.71,.73,YTOP},{-.20,-.22,-.25,-.30,-.37,-.45,-.53,-.60,-.60,-.54,-.46,-.38,-.34}};
    Tab nn{{0,.05,.35,.70,YTOP},{3.2,3.2,3.1,2.4,2.2}};
    W=dense(w,DN,YTOP,10); ZF=dense(zf,DN,YTOP,10); ZB=dense(zb,DN,YTOP,10); NN=dense(nn,DN,YTOP,10);
  }
  float get(const vector<float>&a,float y){ float f=clampf(y,0,YTOP)/YTOP*DN; int i=min(DN-1,(int)f); float t=f-i; return a[i]*(1-t)+a[i+1]*t; }
} PR;

// base superellipse shell point at (theta rad, y). shrink scales w/depth about centre
static V3 basePt(float th,float y,float shrink=1.f){
  y=clampf(y,0,YTOP);
  float w=PR.get(PR.W,y)*shrink, zf=PR.get(PR.ZF,y), zb=PR.get(PR.ZB,y), n=PR.get(PR.NN,y);
  float hd=(zf-zb)*0.5f*shrink, zc=(zf+zb)*0.5f;
  float s=sin(th),c=cos(th);
  return { w*sgnpow(s,2.f/n), y, zc+hd*sgnpow(c,2.f/n) };
}
static float ybot(float th){ th=fabs(th); float d=th*180.f/PI; if(d<=90) return 0.13f*pow(d/90.f,1.3f); return 0.13f+0.34f*smooth((d-90.f)/90.f); }

// ---------- displacement: panels, seams ----------
struct Panel{ float thc,hth,yc,hy,h,cham; };
static vector<Panel> panels;
static const float DEG2LEN=0.0035f;
static float panelSdf(const Panel&p,float thm,float y){
  float dx=fabs(thm-p.thc)*DEG2LEN-p.hth*DEG2LEN, dy=fabs(y-p.yc)-p.hy;
  float box=max(dx,dy);
  float oct=(dx+dy+p.cham)*0.7071f; // chamfer
  return max(box,oct);
}
static float gGroove=0;
static float displacement(float thDeg,float y){
  gGroove=0;
  float thm=fabs(thDeg); if(thm>180) thm=360-thm;
  float d=0;
  for(auto&p:panels){
    float s=panelSdf(p,thm,y);
    d+=p.h*smooth(-s/0.007f);
    float g=(s-0.003f)/0.0028f; float gv=exp(-g*g); d-=0.0075f*gv; gGroove=max(gGroove,gv);
  }
  // front crest
  float cr=exp(-pow(thm/8.f,2.f))*smooth((y-0.08f)/0.06f)*(1-smooth((y-0.62f)/0.08f));
  d+=0.012f*cr;
  return d;
}
static V3 shellPt(float thDeg,float y,float shrink=1.f,bool disp=true){
  float th=thDeg*PI/180.f;
  V3 b=basePt(th,y,shrink);
  if(!disp) return b;
  float e=1e-3f;
  V3 a=basePt(th+e,y,shrink)-basePt(th-e,y,shrink), c=basePt(th,y+e,shrink)-basePt(th,y-e,shrink);
  V3 n=norm(cross(a,c));
  float zc=(PR.get(PR.ZF,y)+PR.get(PR.ZB,y))*0.5f;
  if(dot(n,b-V3{0,y,zc})<0) n=n*-1.f;
  return b+n*displacement(thDeg,y);
}
static V3 shellNormal(float thDeg,float y){
  float e=0.4f, ey=0.004f;
  V3 a=shellPt(thDeg+e,y)-shellPt(thDeg-e,y), c=shellPt(thDeg,y+ey)-shellPt(thDeg,y-ey);
  V3 n=norm(cross(a,c)); float zc=(PR.get(PR.ZF,y)+PR.get(PR.ZB,y))*0.5f;
  if(dot(n,shellPt(thDeg,y)-V3{0,y,zc})<0) n=n*-1.f; return n;
}
static float thetaFromX(float x,float y){ float w=PR.get(PR.W,y),n=PR.get(PR.NN,y); float r=clampf(fabs(x)/w,0,1); float s=asin(pow(r,n/2.f)); return (x<0?-1:1)*s*180.f/PI; }
static float thetaFromZ(float z,float y,float sideSign){ float zf=PR.get(PR.ZF,y),zb=PR.get(PR.ZB,y),n=PR.get(PR.NN,y); float zc=(zf+zb)/2,hd=(zf-zb)/2; float c=clampf((z-zc)/hd,-1,1); float cc=(c<0?-1:1)*pow(fabs(c),n/2.f); return sideSign*acos(clampf(cc,-1,1))*180.f/PI; }

// ---------- build ----------
static Mesh armor, mech, cblk, cred;
static const V3 DARK={1,1,1};

static void buildShell(Mesh&m,float shrink,bool disp,bool dirt,function<float(float)> yb,int NT,int NV){
  size_t idx0=m.idx.size();
  m.pos.reserve(NT*NV+2);
  vector<vector<int>> g(NV+1,vector<int>(NT));
  int top=-1;
  auto tint=[&](V3 p,float d)->V3{ if(!dirt) return {1,1,1}; float n=vnoise(p*14.f)*0.5f+vnoise(p*45.f)*0.3f+vnoise(p*3.f)*0.2f; float t=0.95f+0.07f*n-0.10f*max(0.f,vnoise(p*9.f+V3{5,5,5})-0.62f)*2.f; t*=1.f-0.45f*gGroove; return {t,t,t*0.985f}; };
  top=m.addV({0,YTOP,(PR.get(PR.ZF,YTOP)+PR.get(PR.ZB,YTOP))*0.5f},{1,1,1});
  for(int v=1;v<=NV;v++) for(int i=0;i<NT;i++){
    float thD=360.f*i/NT; if(thD>180) thD-=360;
    float th=thD*PI/180.f; float yy=YTOP-(float)v/NV*(YTOP-yb(th));
    V3 p=shellPt(thD,yy,shrink,disp);
    float d= disp? displacement(thD,yy):0;
    g[v][i]=m.addV(p,tint(p,d));
  }
  // orientation: theta increases toward +x at front; verified by volume check
  for(int i=0;i<NT;i++){ int j=(i+1)%NT; m.tri(top,g[1][j],g[1][i]); }
  for(int v=1;v<NV;v++) for(int i=0;i<NT;i++){ int j=(i+1)%NT; m.quad(g[v][i],g[v][j],g[v+1][j],g[v+1][i]); }
  // bottom cap: fan to centroid of rim
  V3 c{0,0,0}; for(int i=0;i<NT;i++) c=c+m.pos[g[NV][i]]; c=c*(1.f/NT);
  int cc=m.addV(c,{.7f,.7f,.7f});
  for(int i=0;i<NT;i++){ int j=(i+1)%NT; m.tri(cc,g[NV][i],g[NV][j]); }
  for(size_t i=idx0;i<m.idx.size();i+=3) swap(m.idx[i+1],m.idx[i+2]); // outward winding
}

// detail: oriented box on the shell surface
static void surfBox(Mesh&m,float thDeg,float y,float roll,V3 h,float lift=0.0015f,bool mirror=true,V3 tint={1,1,1},bool useDisp=true){
  for(int s=(mirror&&fabs(thDeg)>0.01f?-1:1); s<=1; s+=2){
    float t=thDeg*s; V3 P=shellPt(t,y,1.f,useDisp); V3 N=shellNormal(t,y);
    Frame f=makeFrame(N,roll*s);
    addBox(m,P+N*lift,f.U,f.V,f.W,h,tint);
  }
}
static void surfBoxXY(Mesh&m,float x,float y,float roll,V3 h,float lift=0.0015f,bool mirror=true){ surfBox(m,thetaFromX(x,y),y,roll,h,lift,mirror); }
static void surfBoxZY(Mesh&m,float z,float y,float roll,V3 h,float lift=0.0015f){ surfBox(m,thetaFromZ(z,y,1),y,roll,h,lift,true); }

static vector<V3> catmull(const vector<V3>&c,int per){
  vector<V3> o; int n=c.size();
  for(int i=0;i<n-1;i++){ V3 p0=c[max(0,i-1)],p1=c[i],p2=c[i+1],p3=c[min(n-1,i+2)];
    for(int k=0;k<per;k++){ float t=(float)k/per,t2=t*t,t3=t2*t;
      o.push_back(((p1*2.f)+(p2-p0)*t+(p0*2.f-p1*5.f+p2*4.f-p3)*t2+(p1*3.f-p0-p2*3.f+p3)*t3)*0.5f); } }
  o.push_back(c.back()); return o;
}
// cable with ring collars: ctrl points, radius, collars at arc-length fractions
static void cable(Mesh&m,vector<V3> ctrl,float r,vector<float> collars,int S,float step=0.02f,float collarScale=1.32f,float collarW=0.011f){
  vector<V3> d=catmull(ctrl,24); vector<float> L(d.size(),0);
  for(size_t i=1;i<d.size();i++) L[i]=L[i-1]+len(d[i]-d[i-1]);
  float tot=L.back();
  vector<float> ss; for(float s=0;s<tot;s+=step) ss.push_back(s); ss.push_back(tot);
  auto radiusAt=[&](float s){ float k=1; for(float f:collars){ float c=f*tot; float a=fabs(s-c); if(a<collarW) k=max(k,collarScale); else if(a<collarW+0.004f) k=max(k,1+(collarScale-1)*(1-(a-collarW)/0.004f)); } return r*k; };
  for(float f:collars){ float c=f*tot; for(float o:{-collarW-0.004f,-collarW,collarW,collarW+0.004f}) ss.push_back(clampf(c+o,0,tot)); }
  sort(ss.begin(),ss.end()); ss.erase(unique(ss.begin(),ss.end(),[](float a,float b){return fabs(a-b)<1e-4f;}),ss.end());
  vector<V3> P; vector<float> R; size_t j=0;
  for(float s:ss){ while(j+2<L.size() && L[j+1]<s) j++; float f=(s-L[j])/max(1e-6f,L[j+1]-L[j]); f=clampf(f,0,1); P.push_back(d[j]*(1-f)+d[j+1]*f); R.push_back(radiusAt(s)); }
  addTube(m,P,R,S);
}

int main(int argc,char**argv){
  string out= argc>1? argv[1] : "output/head.glb";
  // panels: thc, hth(deg half width), yc, hy, h, chamfer
  panels={
    {0,13,0.63,0.06,0.016,0.02},   // forehead centre plate
    {0,11,0.36,0.17,0.014,0.025},  // nose-bridge strip
    {0,14,0.05,0.05,0.012,0.02},   // chin plate
    {34,14,0.30,0.17,0.020,0.04},  // big cheek plates
    {62,13,0.17,0.08,0.010,0.02},  // lower side jaw
    {30,12,0.60,0.06,0.008,0.02},  // upper front-side plates
    {60,14,0.53,0.07,0.010,0.03},  // temple plates
    {102,18,0.44,0.10,0.016,0.03}, // mid side plate
    {140,52,0.605,0.105,0.018,0.04}, // rear big plate (overhang)
    {150,35,0.40,0.06,0.008,0.02}, // rear lower
    {180,17,0.62,0.07,0.014,0.03},  // back centre plate
    {128,11,0.55,0.05,0.010,0.02},  // rear-side plates
    {0,180,0.67,0.012,0.0,0.0},    // dome seam
    {26,7,0.585,0.04,-0.008,0.02}, // forehead pods (recessed)
  };
  // armour shell
  armor.name="armor"; mech.name="mechanism"; cblk.name="cables_black"; cred.name="cables_red";
  buildShell(armor,1.0f,true,true,[](float th){return ybot(th);},150,102);
  // under-frame (mechanism): slightly smaller, reaches lower at the back
  buildShell(mech,0.90f,false,false,[](float th){ float c=(1-cos(th))*0.5f; return ybot(th)-0.13f*smooth(c*1.6f); },48,22);
  // face sensor + slits (mechanism)
  surfBoxXY(mech,0.0f,0.20f,0,{0.040f,0.018f,0.006f},0.0f,false);
  surfBoxXY(mech,0.0f,0.115f,0,{0.012f,0.006f,0.006f},0.0f,false);
  surfBoxXY(mech,0.0f,0.34f,0,{0.020f,0.010f,0.006f},0.0f,false);
  for(int k=0;k<3;k++){ surfBoxXY(mech,0.10f+0.012f*k,0.40f-0.020f*k,-0.9f,{0.022f,0.0035f,0.006f},0.0f); }
  for(int k=0;k<3;k++){ surfBoxXY(mech,0.12f+0.012f*k,0.20f-0.020f*k,-0.9f,{0.022f,0.0035f,0.006f},0.0f); }
  // forehead slot pods
  // side details
  surfBoxZY(mech,-0.09f,0.60f,0,{0.075f,0.009f,0.006f},0.0f);   // long top slot
  surfBoxZY(mech,-0.15f,0.495f,0,{0.028f,0.015f,0.007f},0.0f);   // vent block
  for(int k=0;k<4;k++) surfBoxZY(mech,0.00f+0.012f*k,0.24f-0.016f*k+0.0f,-0.7f,{0.018f,0.003f,0.006f},0.0f);
  surfBoxZY(mech,-0.48f,0.60f,1.57f,{0.020f,0.004f,0.006f},0.0f);
  surfBoxZY(mech,-0.51f,0.54f,1.57f,{0.020f,0.004f,0.006f},0.0f);
  // jaw hinge discs
  for(int s=-1;s<=1;s+=2){
    addCyl(mech,{s*0.15f,0.14f,-0.14f},{s*0.215f,0.14f,-0.14f},0.034f,0.034f,20);
    addCyl(mech,{s*0.21f,0.14f,-0.14f},{s*0.228f,0.14f,-0.14f},0.020f,0.020f,16);
  }
  // spine (segmented) behind + T block + front neck plates
  for(int i=0;i<10;i++){ float y0=-0.27f+0.062f*i; addCyl(mech,{0,y0,-0.57f},{0,y0+0.046f,-0.57f},0.034f,0.034f,14); addCyl(mech,{0,y0+0.046f,-0.57f},{0,y0+0.062f,-0.57f},0.046f,0.046f,14); }
  addBoxAA(mech,{0,0.36f,-0.55f},{0.075f,0.030f,0.030f});
  addBoxAA(mech,{0,0.30f,-0.57f},{0.030f,0.030f,0.022f});
  for(int i=0;i<5;i++){ float y=-0.045f-0.047f*i; float hw=0.062f-0.004f*i; addBoxAA(mech,{0,y,-0.245f},{hw,0.020f,0.055f}); }
  // black cables (thin, many)
  struct CB{float xb,zb,r;};
  vector<CB> cbs={{0.040f,-0.34f,0.022f},{0.085f,-0.44f,0.023f},{0.125f,-0.36f,0.022f},{0.190f,-0.40f,0.024f},{0.225f,-0.31f,0.022f},{0.250f,-0.44f,0.022f},{0.160f,-0.49f,0.022f}};
  int ci=0;
  for(auto&c:cbs) for(int s=-1;s<=1;s+=2){
    float x=s*c.xb; float topx=x*0.45f;
    vector<V3> ctrl={{topx,0.34f,c.zb-0.10f},{x*0.9f,0.18f,c.zb-0.05f},{x,-0.04f,c.zb},{x,-0.20f,c.zb},{x,-0.27f,c.zb}};
    float o=0.07f*(ci%4);
    cable(cblk,ctrl,c.r,{0.40f+o,0.62f+0.04f*(ci%3),0.82f},8,0.03f,1.55f,0.006f);
    ci++;
  }
  // rear thick pipes bending down into the bundle
  for(int s=-1;s<=1;s+=2){
    vector<V3> ctrl={{s*0.10f,0.43f,-0.30f},{s*0.10f,0.43f,-0.50f},{s*0.10f,0.42f,-0.58f},{s*0.11f,0.32f,-0.62f},{s*0.12f,0.15f,-0.60f}};
    cable(cblk,ctrl,0.033f,{0.2f,0.45f},10,0.03f,1.25f,0.012f);
  }
  // red cables (inner)
  for(int s=-1;s<=1;s+=2){
    float x=s*0.150f; float z=-0.53f;
    vector<V3> ctrl={{x*0.9f,0.30f,z+0.06f},{x,0.12f,z+0.03f},{x,-0.05f,z},{x,-0.20f,z},{x,-0.27f,z}};
    cable(cred,ctrl,0.010f,{},6,0.03f);
  }
  armor.computeNormals(); mech.computeNormals(); cblk.computeNormals(); cred.computeNormals();
  // drop degenerate triangles
  for(Mesh* m: {&armor,&mech,&cblk,&cred}){
    vector<uint32_t> ni; for(size_t i=0;i<m->idx.size();i+=3){ V3 a=m->pos[m->idx[i]],b=m->pos[m->idx[i+1]],c=m->pos[m->idx[i+2]]; if(len(cross(b-a,c-a))>1e-12f){ ni.push_back(m->idx[i]);ni.push_back(m->idx[i+1]);ni.push_back(m->idx[i+2]); } }
    m->idx=ni;
  }
  vector<MatDef> mats={{"armor_offwhite",0.80f,0.79f,0.76f,0.08f,0.55f},{"mechanism_black",0.0103f,0.0103f,0.0112f,0.4f,0.5f},{"cables_black_mat",0.0103f,0.0103f,0.0112f,0.4f,0.5f},{"cables_red_mat",0.195f,0.014f,0.014f,0.3f,0.55f}};
  // note: baseColorFactor is linear. #e8e6e1 -> (0.807,0.791,0.753) ; #1a1a1c -> (0.0103,0.0103,0.0116) ; #7a1f1f -> (0.195,0.014,0.014)
  vector<Mesh*> ms={&armor,&mech,&cblk,&cred};
  if(!writeGLB(out,ms,mats)){ fprintf(stderr,"cannot write %s\n",out.c_str()); return 1; }
  size_t tot=0; for(auto m:ms){ printf("%-14s verts=%zu tris=%zu\n",m->name.c_str(),m->pos.size(),m->triCount()); tot+=m->triCount(); }
  printf("total tris=%zu\n",tot);
  return 0;
}
