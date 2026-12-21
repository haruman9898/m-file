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
static const float YTOP=0.725f;
static const int DN=500;
struct Profile {
  vector<float> W,ZF,ZB,NN;
  Profile(){
    // tables measured from the side silhouette (ZF/ZB, grid overlay on the 4-view sheet) and front view (W)
    Tab w{{0,.05,.10,.15,.20,.25,.30,.40,.50,.60,.66,.70,.715,YTOP},{.045,.075,.10,.12,.135,.15,.16,.195,.232,.228,.20,.13,.06,0}};
    Tab zf{{0,.05,.10,.15,.20,.25,.30,.35,.40,.45,.50,.55,.60,.65,.70,.715,YTOP},{.20,.225,.245,.26,.27,.29,.31,.335,.345,.345,.335,.31,.28,.22,.10,.04,-.02}};
    Tab zb{{0,.10,.20,.30,.40,.45,.50,.55,.60,.64,.68,.70,.715,YTOP},{-.15,-.20,-.24,-.27,-.30,-.33,-.36,-.375,-.37,-.33,-.27,-.20,-.12,-.08}};
    Tab nn{{0,.05,.35,.70,YTOP},{3.4,3.4,3.3,2.6,2.2}};
    W=dense(w,DN,YTOP,4); ZF=dense(zf,DN,YTOP,3); ZB=dense(zb,DN,YTOP,4); NN=dense(nn,DN,YTOP,10);
    // optional silhouette-fit corrections (tools/fit_corr.py)
    if(FILE*f=fopen("work/corr.txt","r")){ char key[8]; int n; while(fscanf(f,"%7s %d",key,&n)==2){ vector<float> ys(n),vs(n); for(int i=0;i<n;i++) if(fscanf(f,"%f %f",&ys[i],&vs[i])!=2) break;
        vector<float>* T= string(key)=="W"?&W: string(key)=="ZF"?&ZF:&ZB;
        for(int i=0;i<=DN;i++){ float y=YTOP*i/DN; size_t k=0; while(k+2<ys.size()&&ys[k+1]<y)k++; float t=clampf((y-ys[k])/(ys[k+1]-ys[k]),0,1); (*T)[i]+=vs[k]*(1-t)+vs[k+1]*t; } }
      fclose(f); }
  }
  float get(const vector<float>&a,float y){ float f=clampf(y,0,YTOP)/YTOP*DN; int i=min(DN-1,(int)f); float t=f-i; return a[i]*(1-t)+a[i+1]*t; }
} PR;

// base superellipse shell point at (theta rad, y). shrink scales w/depth about centre
// horizontal section: convex polygon through points of the superellipse at the facet angles, softened toward the ellipse
static void sectionPt(float th,float n,float&u,float&v){
  static const float A[]={0,30,70,118,180}; const int NA=5; static const float VS[]={1.035f,1.0f,1.0f,1.0f,1.0f}; static const float US[]={1,1.03f,1.04f,1.03f,1};
  float a=fabs(th); float sg=th<0?-1.f:1.f; float d=a*180.f/PI; int i=0; while(i<NA-2 && d>A[i+1]) i++;
  auto P=[&](int k,float&x,float&z){ float r=A[k]*PI/180.f; x=US[k]*sgnpow(sin(r),2.f/n); z=VS[k]*sgnpow(cos(r),2.f/n); };
  float x0,z0,x1,z1; P(i,x0,z0); P(i+1,x1,z1); float dx=sin(a),dz=cos(a), ex=x1-x0,ez=z1-z0;
  float den=dx*ez-dz*ex; float f= fabs(den)>1e-9f? -(dx*z0-dz*x0)/den : 0; f=clampf(f,0,1);
  float px=x0+f*ex,pz=z0+f*ez; float sx=sgnpow(sin(a),2.f/n), sz=sgnpow(cos(a),2.f/n);
  u=sg*(0.78f*px+0.22f*sx); v=0.78f*pz+0.22f*sz;
}
static V3 basePt(float th,float y,float shrink=1.f){
  y=clampf(y,0,YTOP);
  float w=PR.get(PR.W,y)*shrink, zf=PR.get(PR.ZF,y), zb=PR.get(PR.ZB,y), n=PR.get(PR.NN,y);
  float hd=(zf-zb)*0.5f*shrink, zc=(zf+zb)*0.5f;
  float u,v; sectionPt(th,n,u,v);
  return { w*u, y, zc+hd*v };
}
static float ybot(float th){ th=fabs(th); float d=th*180.f/PI;
  static const float K[]={0,0.0f, 25,0.015f, 45,0.07f, 65,0.15f, 90,0.235f, 115,0.33f, 140,0.43f, 165,0.49f, 180,0.50f};
  for(int i=0;i<16;i+=2){ if(d<=K[i+2]){ float f=(d-K[i])/(K[i+2]-K[i]); return K[i+1]*(1-f)+K[i+3]*f; } } return 0.5f; }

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
    d+=0.20f*p.h*smooth(-s/0.012f);
    float g=(s-0.003f)/0.0028f; float gv=exp(-g*g); d-=0.0030f*gv; gGroove=max(gGroove,gv);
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


// mesh dump for rast / bake tools
static void dumpMesh(const string&path,vector<Mesh*>&ms,vector<MatDef>&mats){
  FILE*f=fopen(path.c_str(),"wb"); int n=ms.size(); fwrite(&n,4,1,f);
  for(int i=0;i<n;i++){ Mesh&m=*ms[i]; char nm[32]={0}; snprintf(nm,32,"%s",m.name.c_str()); fwrite(nm,32,1,f); int nv=m.pos.size(),nt=m.idx.size()/3; fwrite(&nv,4,1,f);fwrite(&nt,4,1,f);
    float c[3]={mats[i].r,mats[i].g,mats[i].b}; fwrite(c,12,1,f); fwrite(&mats[i].metal,4,1,f); fwrite(&mats[i].rough,4,1,f); int ht=0; fwrite(&ht,4,1,f);
    fwrite(m.pos.data(),12,nv,f);fwrite(m.nrm.data(),12,nv,f);fwrite(m.col.data(),12,nv,f);fwrite(m.uv.data(),8,nv,f); fwrite(m.idx.data(),12,nt,f);} fclose(f); }

// ---------- neck profile (from silhouettes, work/profile.txt) ----------
static const float YB=-0.20f;
static vector<float> NW,NZF,NZB;
static void loadNeck(const char*path){
  FILE*f=fopen(path,"r"); if(!f){fprintf(stderr,"no %s\n",path);exit(1);} char key[16]; int n;
  while(fscanf(f,"%15s %d",key,&n)==2){ vector<float> v(n); for(int i=0;i<n;i++){ float y; fscanf(f,"%f %f",&y,&v[i]); } string k=key; if(k=="NW")NW=v; else if(k=="NZF")NZF=v; else if(k=="NZB")NZB=v; }
  fclose(f);
}
static float nget(const vector<float>&a,float y){ float f=(y+0.24f)/0.01f; f=clampf(f,0,(float)a.size()-1.001f); int i=(int)f; float t=f-i; return a[i]*(1-t)+a[i+1]*t; }
static float neckHW(float y){ float w=nget(NW,y); w=clampf(w,0.14f,0.27f); if(y>0.05f) w=min(w,0.20f-0.2f*(y-0.05f)); return w; }
static float neckZF(float y){ float zf=nget(NZF,y)-0.012f; if(y>0.0f) zf=min(zf,0.05f-0.1f*y); return zf; }
static V3 neckPt(float xi,float f,float y){ float zb=nget(NZB,y)+0.04f, zf=neckZF(y)-0.03f; return {xi*neckHW(y)*0.92f,y,zb+f*(zf-zb)}; }
static void ellipLoft(Mesh&m,float y0,float y1,float step,float k){
  int S=20; vector<vector<int>> ring; vector<float> yy; for(float y=y0;y<y1+1e-4f;y+=step) yy.push_back(y); if(yy.back()<y1-1e-4f) yy.push_back(y1);
  for(float y:yy){ float zb=nget(NZB,y)+0.03f,zf=neckZF(y)-0.02f; float zc=(zb+zf)/2,rz=(zf-zb)/2*k*1.1f,rx=neckHW(y)*k; vector<int> r; for(int i=0;i<S;i++){ float a=2*PI*i/S; r.push_back(m.addV({rx*cos(a),y,zc-rz*sin(a)})); } ring.push_back(r); }
  for(size_t i=0;i+1<ring.size();i++) for(int k2=0;k2<S;k2++){ int k3=(k2+1)%S; m.quad(ring[i][k2],ring[i][k3],ring[i+1][k3],ring[i+1][k2]); }
  for(int e=0;e<2;e++){ auto&r=ring[e?ring.size()-1:0]; V3 c{0,0,0}; for(int i:r) c=c+m.pos[i]; c=c*(1.f/S); int ci=m.addV(c); for(int i=0;i<S;i++){ int j=(i+1)%S; if(e==0) m.tri(ci,r[j],r[i]); else m.tri(ci,r[i],r[j]); } }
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
  buildShell(armor,1.0f,true,true,[](float th){return ybot(th);},140,100);
  loadNeck("work/profile.txt");
  // under-frame (mechanism): slightly smaller shell inside the armour
  buildShell(mech,0.90f,false,false,[](float th){ float c=(1-cos(th))*0.5f; return ybot(th)-0.10f*smooth(c*1.6f); },48,22);
  // face sensor + slits (mechanism)
  surfBoxXY(mech,0.0f,0.20f,0,{0.040f,0.018f,0.006f},0.0f,false);
  surfBoxXY(mech,0.0f,0.115f,0,{0.012f,0.006f,0.006f},0.0f,false);
  surfBoxXY(mech,0.0f,0.34f,0,{0.020f,0.010f,0.006f},0.0f,false);
  for(int k=0;k<3;k++){ surfBoxXY(mech,0.10f+0.012f*k,0.40f-0.020f*k,-0.9f,{0.022f,0.0035f,0.006f},0.0f); }
  for(int k=0;k<3;k++){ surfBoxXY(mech,0.12f+0.012f*k,0.20f-0.020f*k,-0.9f,{0.022f,0.0035f,0.006f},0.0f); }
  surfBoxZY(mech,0.00f,0.60f,0,{0.075f,0.009f,0.006f},0.0f);
  surfBoxZY(mech,-0.02f,0.40f,0,{0.028f,0.015f,0.007f},0.0f);
  for(int k=0;k<4;k++) surfBoxZY(mech,0.17f+0.012f*k,0.24f-0.016f*k,-0.7f,{0.018f,0.003f,0.006f},0.0f);
  surfBoxZY(mech,-0.34f,0.60f,1.57f,{0.020f,0.004f,0.006f},0.0f);
  surfBoxZY(mech,-0.36f,0.54f,1.57f,{0.020f,0.004f,0.006f},0.0f);
  for(int s=-1;s<=1;s+=2){
    // jaw hinge discs
    addCyl(mech,{s*0.12f,0.17f,0.13f},{s*0.185f,0.17f,0.13f},0.034f,0.034f,20);
    addCyl(mech,{s*0.18f,0.17f,0.13f},{s*0.20f,0.17f,0.13f},0.020f,0.020f,16);
    // dark side pods behind the cheek plate (sticks out beyond the armour in the front view)
    addCyl(mech,{s*0.16f,0.33f,0.0f},{s*0.235f,0.33f,0.0f},0.085f,0.075f,20);
    // grey curved arm (square section) from the rear down to the jaw hinge
    cable(mech,{{s*0.17f,0.335f,-0.34f},{s*0.17f,0.30f,-0.22f},{s*0.17f,0.265f,-0.08f},{s*0.17f,0.235f,0.05f},{s*0.16f,0.20f,0.13f}},0.030f,{0.3f,0.7f},10,0.025f,1.25f,0.010f);
  }
  addCyl(mech,{0,0.02f,0.06f},{0,0.27f,0.06f},0.11f,0.10f,24);  // jaw under-frame
  // neck core (dark fill so the bundle has no see-through gaps)
  ellipLoft(mech,YB,0.30f,0.02f,0.78f);
  // segmented spine (centre, back of neck) + T block
  for(float y0=YB;y0<0.30f;y0+=0.062f){ float zz=nget(NZB,y0)+0.045f; addCyl(mech,{0,y0,zz},{0,y0+0.046f,zz},0.030f,0.030f,12); addCyl(mech,{0,y0+0.046f,zz},{0,y0+0.062f,zz},0.040f,0.040f,12); }
  addBoxAA(mech,{0,0.33f,nget(NZB,0.33f)+0.05f},{0.075f,0.028f,0.028f});
  // black pipes: swept tubes along centre lines read from the side view (z(y) families) and front/back views (x)
  auto fam=[&](int f,float y)->float{ static const float Y[]={-0.2f,0.0f,0.1f,0.30f};
    static const float Z[4][4]={{-0.42f,-0.36f,-0.30f,-0.31f},{-0.22f,-0.17f,-0.19f,-0.22f},{0.0f,-0.05f,-0.08f,-0.10f},{-0.10f,-0.11f,-0.13f,-0.16f}};
    int i=0; while(i<2&&y>Y[i+1]) i++; float t=clampf((y-Y[i])/(Y[i+1]-Y[i]),0,1); return Z[f][i]*(1-t)+Z[f][i+1]*t; };
  struct PP{float x;int f;float r;float ytop;};
  vector<PP> pps={{0.075f,2,0.036f,0.28f},{0.14f,3,0.036f,0.30f},{0.20f,1,0.034f,0.30f},{0.24f,0,0.030f,0.28f},{0.115f,0,0.030f,0.30f},{0.17f,2,0.030f,0.26f},{0.215f,3,0.028f,0.26f}};
  int ci=0;
  for(auto&pp:pps) for(int sg=-1;sg<=1;sg+=2){
    vector<V3> ctrl; for(int k=0;k<=8;k++){ float y=YB+(pp.ytop-YB)*k/8.f; float flare=1.f+0.16f*smooth(-y/0.2f); float x=min(pp.x*flare,neckHW(y)*0.97f);
      float z=clampf(fam(pp.f,y),nget(NZB,y)+pp.r*1.1f,neckZF(y)-pp.r*1.1f); ctrl.push_back({sg*x,y,z}); }
    float o=0.07f*(ci%4); cable(cblk,ctrl,pp.r,{0.28f+o,0.55f+0.05f*(ci%3),0.80f},10,0.025f,1.35f,0.008f); ci++;
  }
  // rear thick pipes (go back past the armour lip, then bend down into the bundle)
  for(int s=-1;s<=1;s+=2){
    cable(cblk,{{s*0.11f,0.20f,-0.20f},{s*0.11f,0.30f,-0.08f},{s*0.11f,0.345f,-0.20f},{s*0.11f,0.375f,-0.30f},{s*0.11f,0.395f,-0.35f}},0.036f,{0.55f,0.8f},10,0.03f,1.28f,0.012f);
    cable(cblk,{{s*0.16f,0.20f,-0.15f},{s*0.16f,0.38f,-0.05f},{s*0.16f,0.44f,-0.15f},{s*0.16f,0.46f,-0.26f},{s*0.16f,0.47f,-0.33f}},0.030f,{0.5f,0.8f},10,0.03f,1.28f,0.012f);
  }
  // red cables: one per side, inside (nearer the centre than) the outer black pipes
  for(int sg=-1;sg<=1;sg+=2){ vector<V3> ctrl; for(int k=0;k<=8;k++){ float y=YB+(0.30f-YB)*k/8.f; float z=clampf(fam(1,y)+0.0f,nget(NZB,y)+0.02f,neckZF(y)-0.02f); ctrl.push_back({sg*0.165f*(1.f+0.12f*smooth(-y/0.2f)),y,z-0.045f}); }
    cable(cred,ctrl,0.011f,{},8,0.025f); }
  armor.computeNormals(); mech.computeNormals(); cblk.computeNormals(); cred.computeNormals();
  // drop degenerate triangles
  for(Mesh* m: {&armor,&mech,&cblk,&cred}){
    vector<uint32_t> ni; for(size_t i=0;i<m->idx.size();i+=3){ V3 a=m->pos[m->idx[i]],b=m->pos[m->idx[i+1]],c=m->pos[m->idx[i+2]]; if(len(cross(b-a,c-a))>1e-12f){ ni.push_back(m->idx[i]);ni.push_back(m->idx[i+1]);ni.push_back(m->idx[i+2]); } }
    m->idx=ni;
  }
  vector<MatDef> mats={{"armor_offwhite",0.80f,0.79f,0.76f,0.08f,0.55f},{"mechanism_black",0.0103f,0.0103f,0.0112f,0.4f,0.5f},{"cables_black_mat",0.0103f,0.0103f,0.0112f,0.4f,0.5f},{"cables_red_mat",0.195f,0.014f,0.014f,0.3f,0.55f}};
  // note: baseColorFactor is linear. #e8e6e1 -> (0.807,0.791,0.753) ; #1a1a1c -> (0.0103,0.0103,0.0116) ; #7a1f1f -> (0.195,0.014,0.014)
  vector<Mesh*> ms={&armor,&mech,&cblk,&cred};
  dumpMesh("work/mesh.bin",ms,mats);
  if(!writeGLB(out,ms,mats)){ fprintf(stderr,"cannot write %s\n",out.c_str()); return 1; }
  size_t tot=0; for(auto m:ms){ printf("%-14s verts=%zu tris=%zu\n",m->name.c_str(),m->pos.size(),m->triCount()); tot+=m->triCount(); }
  printf("total tris=%zu\n",tot);
  return 0;
}
