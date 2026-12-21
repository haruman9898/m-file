// C++ procedural arm (armor / mechanism / black+red cables) fitted to the 4-view silhouettes -> mesh dump + GLB
// Axes: +Y up, +Z front, +X = screen right in the front view. Origin: x=0,z=0 at the shoulder cap centre, y=0 at the fingertips (y=1 shoulder end).
#include "glb.h"
#include <cstdio>
#include <functional>
using namespace std;
static const float PI=(float)M_PI;
static float clampf(float v,float a,float b){return v<a?a:(v>b?b:v);}
static float sgnpow(float v,float p){ return (v<0?-1.f:1.f)*pow(fabs(v),p); }
static float lerpTab(const float*Y,const float*V,int n,float y){ if(y<=Y[0])return V[0]; for(int i=0;i+1<n;i++) if(y<=Y[i+1]){ float t=(y-Y[i])/(Y[i+1]-Y[i]); t=t*t*(3-2*t); return V[i]*(1-t)+V[i+1]*t;} return V[n-1]; }

// ---- per-row profile of the arm (work/profile.txt: y xc hw zc hd, from the silhouettes) ----
static vector<float> PY,PXC,PHW,PZC,PHD;
static void loadProfile(const char*path){ FILE*f=fopen(path,"r"); if(!f){fprintf(stderr,"no %s\n",path);exit(1);} int n; fscanf(f,"%d",&n); for(int i=0;i<n;i++){ float y,a,b,c,d; fscanf(f,"%f %f %f %f %f",&y,&a,&b,&c,&d); PY.push_back(y);PXC.push_back(a);PHW.push_back(b);PZC.push_back(c);PHD.push_back(d);} fclose(f); }
static float tab(const vector<float>&v,float y){ float f=clampf(y,0,1)/0.01f; int i=min((int)f,(int)v.size()-2); float t=f-i; return v[i]*(1-t)+v[i+1]*t; }
static float XC(float y){return tab(PXC,y);} static float ZC(float y){return tab(PZC,y);}
static float HW(float y){return tab(PHW,y);} static float HD(float y){return tab(PHD,y);}
static Mesh armor, mech, cblk, cred;
#include <map>
#include <string>
static map<string,float> PRM;
static float P(const char*k,float d){ auto it=PRM.find(k); return it==PRM.end()?d:it->second; }
static void loadParams(const char*path){ FILE*f=fopen(path,"r"); if(!f) return; char k[64]; float v; while(fscanf(f,"%63s %f",k,&v)==2) PRM[k]=v; fclose(f); }
static float smooth01(float t){ t=clampf(t,0,1); return t*t*(3-2*t); }
static V3 armPt(float y,float thDeg,float kx,float kz,float n){ float th=thDeg*PI/180; return {XC(y)+HW(y)*kx*sgnpow(sin(th),2.f/n),y,ZC(y)+HD(y)*kz*sgnpow(cos(th),2.f/n)}; }
// closed loft along the arm (rows y0..y1)
static void armLoft(Mesh&m,float y0,float y1,float step,float kx,float kz,float n,int S){
  size_t i0=m.idx.size();
  vector<vector<int>> ring; vector<float> ys; for(float y=y0;y<y1+1e-4f;y+=step) ys.push_back(min(y,y1));
  for(float y:ys){ vector<int> r; for(int i=0;i<S;i++) r.push_back(m.addV(armPt(y,360.f*i/S,kx,kz,n))); ring.push_back(r); }
  for(size_t i=0;i+1<ring.size();i++) for(int k=0;k<S;k++){ int k2=(k+1)%S; m.quad(ring[i][k],ring[i+1][k],ring[i+1][k2],ring[i][k2]); }
  for(int e=0;e<2;e++){ auto&r=ring[e?ring.size()-1:0]; V3 c{0,0,0}; for(int i:r) c=c+m.pos[i]; c=c*(1.f/S); int ci=m.addV(c); for(int i=0;i<S;i++){ int j=(i+1)%S; if(e==0) m.tri(ci,r[i],r[j]); else m.tri(ci,r[j],r[i]); } }
  // orientation: outward (signed volume)
  double vol=0; for(size_t i=i0;i<m.idx.size();i+=3){ V3 a=m.pos[m.idx[i]],b=m.pos[m.idx[i+1]],d=m.pos[m.idx[i+2]]; vol+=dot(a,cross(b,d)); }
  if(vol<0) for(size_t i=i0;i<m.idx.size();i+=3) swap(m.idx[i+1],m.idx[i+2]);   // the loft was inside-out: culled in the viewer and baked from the opposite view
}
// armour plate standing off the core (theta from the front, +x side positive), edges rolled in, skirt to the core
static void plate(Mesh&m,float y0,float y1,float t0,float t1,float lift,float ch,float n=2.8f,int NA=0,int NY=9,float drop=0.f){
  auto TOP=[&](float th){ return y1-drop*(1-cos(th*PI/180))*0.5f; };
  if(NA<=0) NA=max(6,(int)((t1-t0)/7)); vector<vector<int>> g(NY+1,vector<int>(NA+1));
  auto pt=[&](float y,float th,float off){ V3 b=armPt(y,th,1,1,n); V3 dth=armPt(y,th+0.5f,1,1,n)-armPt(y,th-0.5f,1,1,n), dy=armPt(y+0.004f,th,1,1,n)-armPt(y-0.004f,th,1,1,n); V3 nr=norm(cross(dth,dy)); V3 cen{XC(y),y,ZC(y)}; if(dot(nr,b-cen)<0) nr=nr*-1.f; return b+nr*off; };
  size_t i0=m.idx.size();
  for(int j=0;j<=NY;j++) for(int i=0;i<=NA;i++){ float fy=(float)j/NY, fa=(float)i/NA; float th=t0+(t1-t0)*fa, y=y0+(TOP(th)-y0)*fy;
    float ey=min(fy,1-fy)*(y1-y0), ea=min(fa,1-fa)*(t1-t0)*0.0016f; float e=min(ey,ea); float roll=smooth01(e/ch); float off=lift*(0.35f+0.65f*roll);
    g[j][i]=m.addV(pt(y,th,off)); }
  for(int j=0;j<NY;j++) for(int i=0;i<NA;i++) m.quad(g[j][i],g[j+1][i],g[j+1][i+1],g[j][i+1]);
  auto skirt=[&](int j,int i,int j2,int i2){ float th=t0+(t1-t0)*i/(float)NA, th2=t0+(t1-t0)*i2/(float)NA, y=y0+(TOP(th)-y0)*j/(float)NY, y2=y0+(TOP(th2)-y0)*j2/(float)NY;
    int a=g[j][i],b=g[j2][i2]; int c=m.addV(pt(y2,th2,-0.004f)),d=m.addV(pt(y,th,-0.004f)); m.quad(a,b,c,d); };
  for(int i=0;i<NA;i++){ skirt(0,i+1,0,i); skirt(NY,i,NY,i+1); }
  for(int j=0;j<NY;j++){ skirt(j,0,j+1,0); skirt(j+1,NA,j,NA); }
  double sc=0; for(size_t k=i0;k<m.idx.size();k+=3){ V3 a=m.pos[m.idx[k]],b=m.pos[m.idx[k+1]],c=m.pos[m.idx[k+2]]; V3 n2=cross(b-a,c-a); V3 cen=(a+b+c)*(1.f/3); V3 ax{XC(cen.y),cen.y,ZC(cen.y)}; sc+=dot(n2,cen-ax); }
  if(sc<0) for(size_t k=i0;k<m.idx.size();k+=3) swap(m.idx[k+1],m.idx[k+2]);
}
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

static void dumpMesh(const string&path,vector<Mesh*>&ms,vector<MatDef>&mats){
  FILE*f=fopen(path.c_str(),"wb"); int n=ms.size(); fwrite(&n,4,1,f);
  for(int i=0;i<n;i++){ Mesh&m=*ms[i]; char nm[32]={0}; snprintf(nm,32,"%s",m.name.c_str()); fwrite(nm,32,1,f); int nv=m.pos.size(),nt=m.idx.size()/3; fwrite(&nv,4,1,f);fwrite(&nt,4,1,f);
    float c[3]={mats[i].r,mats[i].g,mats[i].b}; fwrite(c,12,1,f); fwrite(&mats[i].metal,4,1,f); fwrite(&mats[i].rough,4,1,f); int ht=0; fwrite(&ht,4,1,f);
    fwrite(m.pos.data(),12,nv,f);fwrite(m.nrm.data(),12,nv,f);fwrite(m.col.data(),12,nv,f);fwrite(m.uv.data(),8,nv,f); fwrite(m.idx.data(),12,nt,f);} fclose(f); }


// finger: chain of capsules from p0 along dir (unit), segment lengths L[], radius r0->r1, curl (deg per joint, toward +z)
static const V3 DARKA{0.2f,0.2f,0.2f};
static const V3 FT{0.52f,0.52f,0.52f}, FJ{0.58f,0.58f,0.58f};   // finger tint -> flat dark grey in the bake
static void finger(Mesh&m,V3 p0,V3 dir,vector<float> L,float r0,float r1,float curlDeg){
  V3 p=p0; V3 d=dir; int n=L.size(); ETINT=FT;
  for(int k=0;k<n;k++){ float ra=r0+(r1-r0)*k/n, rb=r0+(r1-r0)*(k+1)/n; float c=cos(curlDeg*PI/180), s=sin(curlDeg*PI/180);
    d=norm(V3{d.x,d.y*c,d.z+(-d.y)*s});   // curl toward +z
    V3 q=p+d*L[k];
    addCyl(m,p+d*(L[k]*0.07f),q-d*(L[k]*0.07f),ra*0.95f,rb*0.95f,6,FT);                           // box-like (hexagonal) segment
    addCyl(m,q-d*0.011f,q+d*0.003f,rb*1.28f,rb*1.28f,6,FJ);                                         // joint block at the far end
    addCyl(m,p-d*0.002f,p+d*0.009f,ra*1.22f,ra*1.22f,6,FJ);                                         // and at the near end
    p=q; }
  addCyl(m,p+d*0.003f,p+d*0.014f,r1*0.80f,r1*0.45f,6,FT); }       // flat-ish tapered fingertip

// ---- hand: joint positions measured on the right-view drawing (2x crop coords X,Y); palm normal = +x, thumb toward +z (front) ----
static V3 HP(float X,float Y,float x){ float col=980+(X-520)*0.5f, row=1050+Y*0.5f; return {x,(1425-row)/1157.f,(col-1010)/1157.f}; }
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
// hinge: pin across the thickness + a small raised block on the back of the hand (-x)
static void hinge(Mesh&m,V3 c,float w,float t){ addCyl(m,c+V3{-t*0.62f,0,0},c+V3{t*0.62f,0,0},w*0.30f,w*0.30f,12);
  bar(m,c+V3{-t*0.62f,0.009f,0},c+V3{-t*0.62f,-0.009f,0},w*0.55f,t*0.32f,w*0.55f,t*0.32f); }
static void digit(Mesh&m,const vector<V3>&J,float w,float t){ int n=J.size()-1;
  for(int k=0;k<n;k++){ V3 a=J[k],b=J[k+1]; V3 d=norm(b-a); float L=len(b-a); float wa=w*(1-0.09f*k), wb=w*(1-0.09f*(k+1));
    if(k<n-1) bar(m,a+d*0.004f,b-d*0.004f,wa,t*(1-0.08f*k),wb,t*(1-0.08f*(k+1)));
    else { bar(m,a+d*0.004f,a+d*(L*0.68f),wa,t*0.84f,wa*0.92f,t*0.78f); bar(m,a+d*(L*0.68f),b,wa*0.92f,t*0.78f,wa*0.42f,t*0.30f); }   // rounded fingertip
    hinge(m,a,wa,t); }
}
// palm: outline polygon in the hand plane extruded along x with chamfered faces
static void palmSlab(Mesh&m,const vector<V3>&O,float x0,float t){
  int n=O.size(); V3 c{0,0,0}; for(auto&q:O) c=c+q; c=c*(1.f/n);
  auto at=[&](int k,float x,float sc){ V3 q=c+(O[k]-c)*sc; q.x=x; return q; };
  float xs[4]={x0-t/2,x0-t/4,x0+t/4,x0+t/2}, sc[4]={0.84f,1.0f,1.0f,0.84f};
  size_t i0=m.idx.size(); auto tri=[&](V3 a,V3 b,V3 d){ m.tri(m.addV(a),m.addV(b),m.addV(d)); };
  for(int l=0;l<3;l++) for(int k=0;k<n;k++){ int k2=(k+1)%n; tri(at(k,xs[l],sc[l]),at(k,xs[l+1],sc[l+1]),at(k2,xs[l+1],sc[l+1])); tri(at(k,xs[l],sc[l]),at(k2,xs[l+1],sc[l+1]),at(k2,xs[l],sc[l])); }
  for(int k=1;k<n-1;k++){ tri(at(0,xs[0],sc[0]),at(k,xs[0],sc[0]),at(k+1,xs[0],sc[0])); tri(at(0,xs[3],sc[3]),at(k+1,xs[3],sc[3]),at(k,xs[3],sc[3])); }
  fixWinding(m,i0);
}
static void buildHand(Mesh&m){
  size_t v0=m.pos.size(); const float x0=-0.014f;
  palmSlab(m,{HP(690,70,x0),HP(792,66,x0),HP(852,140,x0),HP(882,300,x0),HP(866,352,x0),HP(598,352,x0),HP(586,285,x0),HP(612,110,x0)},x0,0.064f);
  // four fingers: knuckle, two joints, tip (slight curl toward the palm, +x)
  float F[4][9]={{622,368,610,490,612,550,618,608, 0.021f},{695,368,693,520,697,608,702,680, 0.024f},{775,368,788,530,797,633,803,720, 0.025f},{850,362,884,505,899,593,912,674, 0.025f}};
  for(auto&f:F){ vector<V3> J={HP(f[0],f[1],x0),HP(f[2],f[3],x0+0.010f),HP(f[4],f[5],x0+0.026f),HP(f[6],f[7],x0+0.047f)};
    bar(m,J[0]+V3{0,0.022f,0},J[0]+V3{0,-0.004f,0},f[8]*0.95f,0.058f,f[8]*0.95f,0.048f);   // knuckle block
    digit(m,J,f[8],f[8]*1.12f); }
  // thumb: base bone overlapping the palm near the wrist, then two segments
  vector<V3> T={HP(830,112,x0+0.012f),HP(884,222,x0+0.028f),HP(926,322,x0+0.044f),HP(974,430,x0+0.058f)};
  bar(m,T[0],T[1],0.042f,0.052f,0.031f,0.038f);
  ellipsoid(m,(T[0]+T[1])*0.5f+V3{0.008f,0.004f,-0.012f},{0.024f,0.046f,0.028f},0,0,20,14);   // thenar pad
  digit(m,{T[1],T[2],T[3]},0.028f,0.032f);
  // turn the whole hand about the vertical axis through the wrist (tuned with params.txt: handYaw, degrees)
  float a=P("handYaw",35.f)*PI/180; V3 o{x0,0,0.052f}; for(size_t i=v0;i<m.pos.size();i++){ V3 q=m.pos[i]-o; m.pos[i]=o+V3{q.x*cos(a)+q.z*sin(a),q.y,-q.x*sin(a)+q.z*cos(a)}; }
}
int main(int argc,char**argv){
  string out= argc>1? argv[1] : "output/arm.glb";
  armor.name="armor"; mech.name="mechanism"; cblk.name="cables_black"; cred.name="cables_red";
  loadProfile("work/profile.txt"); loadParams("work/params.txt");
  const float YW=0.285f;           // wrist / hand split
  // --- dark core of the arm (elbow/frame): silhouette-fitted loft, a little smaller than the silhouette so the plates stand proud
  armLoft(mech,YW,0.985f,0.01f,0.88f,0.88f,2.6f,40);
  // --- shoulder cap (black drum) and its lighter rim
  addCyl(mech,{XC(0.95f),0.89f,ZC(0.95f)},{XC(0.95f),0.985f,ZC(0.95f)},0.060f,0.062f,32);
  addCyl(mech,{XC(0.99f),0.976f,ZC(0.99f)},{XC(0.99f),1.0f,ZC(0.99f)},0.064f,0.064f,32);
  addCyl(mech,{XC(0.99f),0.998f,ZC(0.99f)},{XC(0.99f),1.006f,ZC(0.99f)},0.050f,0.050f,32);   // stepped top: second ring
  // --- white plates. upper arm: front and back shells with a dark gap at the sides; olecranon plate behind the elbow
  plate(armor,0.715f,0.925f,-74.f,74.f,0.011f,0.026f);  plate(armor,0.715f,0.925f,106.f,254.f,0.011f,0.026f);
  plate(armor,0.640f,0.790f,142.f,218.f,0.016f,0.022f);   // olecranon plate
  // forearm: big front shell, two side plates at the back leaving a dark channel
  plate(armor,0.315f,0.668f,-142.f,142.f,0.011f,0.030f,2.8f,40,9,0.050f);   // forearm shell wraps round the front and both sides; the back centre stays open
  // --- elbow joint: black drum with the axis along x, end caps with a round face (seen in the side views)
  { float y=0.690f; ellipsoid(mech,{XC(y),y,ZC(y)},{0.052f,0.066f,0.058f},0,0,32,22); }   // rounded elbow body (textured from the views, no flat dark box)
  { float y=0.690f; V3 c{XC(y),y,ZC(y)}; addCyl(mech,c+V3{-0.056f,0,0},c+V3{0.056f,0,0},0.037f,0.037f,32);
    for(int sd=-1;sd<=1;sd+=2){ addCyl(mech,c+V3{sd*0.050f,0,0},c+V3{sd*0.064f,0,0},0.043f,0.043f,32); addCyl(mech,c+V3{sd*0.064f,0,0},c+V3{sd*0.073f,0,0},0.043f,0.030f,32); addCyl(mech,c+V3{sd*0.072f,0,0},c+V3{sd*0.076f,0,0},0.020f,0.018f,24); } }
  // --- wrist ring
  // wrist as in the drawing: a strap inside the forearm end, then a ribbed neck down into the palm. Upright discs (axis = y), so no tilted lid shows.
  { auto mix=[&](float y){ float t=clampf((y-0.280f)/0.040f,0,1); float x=-0.016f+(XC(0.320f)+0.016f)*t, z=0.052f+(ZC(0.320f)-0.052f)*t; return V3{x,y,z}; };
    auto disc=[&](float y0,float y1,float r){ V3 c=mix((y0+y1)*0.5f); addCyl(mech,{c.x,y0,c.z},{c.x,y1,c.z},r,r,28); };
    disc(0.303f,0.322f,0.047f);                                                                  // strap
    for(int k=0;k<4;k++){ float y=0.272f+0.008f*k; disc(y,y+0.0055f,0.037f); disc(y+0.0055f,y+0.0085f,0.030f); } }  // ribbed neck
  // --- pipes + red cables in the forearm back channel and in the upper arm gap
  for(int k=-1;k<=1;k++) cable(cblk,{{XC(0.62f)+k*0.024f,0.62f,ZC(0.62f)-0.056f},{XC(0.5f)+k*0.024f,0.5f,ZC(0.5f)-0.060f},{XC(0.4f)+k*0.024f,0.4f,ZC(0.4f)-0.058f},{XC(0.31f)+k*0.020f,0.31f,ZC(0.31f)-0.050f}},0.0165f,{0.2f,0.45f,0.7f,0.9f},12,0.018f,1.3f,0.009f);
  cable(cred,{{XC(0.60f)-0.012f,0.60f,ZC(0.6f)-0.046f},{XC(0.5f)-0.010f,0.5f,ZC(0.5f)-0.049f},{XC(0.4f)-0.013f,0.4f,ZC(0.4f)-0.047f},{XC(0.32f)-0.010f,0.32f,ZC(0.32f)-0.041f}},0.0080f,{},8);
  // internal frame rods in the side gaps of the upper arm (dark rods with collars), so the gap shows machinery instead of a flat black band
  for(int sd=-1;sd<=1;sd+=2){ cable(cblk,{{XC(0.92f)+sd*HW(0.92f)*0.70f,0.92f,ZC(0.92f)+0.012f},{XC(0.85f)+sd*HW(0.85f)*0.74f,0.85f,ZC(0.85f)-0.010f},{XC(0.77f)+sd*HW(0.77f)*0.70f,0.77f,ZC(0.77f)+0.006f}},0.013f,{0.3f,0.6f},10,0.02f,1.35f,0.008f); }
  cable(cred,{{XC(0.93f)+0.060f,0.93f,ZC(0.93f)},{XC(0.86f)+0.066f,0.86f,ZC(0.86f)-0.02f},{XC(0.78f)+0.062f,0.78f,ZC(0.78f)},{XC(0.72f)+0.040f,0.72f,ZC(0.72f)}},0.0075f,{},8);
  cable(cred,{{XC(0.60f)+0.060f,0.60f,ZC(0.6f)},{XC(0.5f)+0.064f,0.5f,ZC(0.5f)+0.01f},{XC(0.4f)+0.058f,0.4f,ZC(0.4f)-0.01f},{XC(0.32f)+0.054f,0.32f,ZC(0.32f)}},0.0075f,{},8);
  // --- hand (palm, four fingers, thumb), black metal, textured from the drawings
  buildHand(mech);
  ETINT={1,1,1};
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
