// Minimal geometry helpers: vectors, mesh builder, closed primitives.
#pragma once
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>
#include <array>
#include <algorithm>

struct V3 { float x=0,y=0,z=0; };
inline V3 operator+(V3 a,V3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline V3 operator-(V3 a,V3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline V3 operator*(V3 a,float s){return {a.x*s,a.y*s,a.z*s};}
inline float dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V3 cross(V3 a,V3 b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float len(V3 a){return std::sqrt(dot(a,a));}
inline V3 norm(V3 a){float l=len(a); return l>1e-12f? a*(1.f/l):V3{0,1,0};}

struct Mesh {
  std::string name;
  std::vector<V3> pos, nrm, col; std::vector<float> uv;   // col = multiplicative vertex tint
  std::vector<uint32_t> idx;
  int addV(V3 p, V3 c={1,1,1}) { pos.push_back(p); nrm.push_back({0,0,0}); col.push_back(c); uv.push_back(0); uv.push_back(0); return (int)pos.size()-1; }
  void tri(int a,int b,int c){ idx.push_back(a); idx.push_back(b); idx.push_back(c); }
  void quad(int a,int b,int c,int d){ tri(a,b,c); tri(a,c,d); }
  size_t triCount() const { return idx.size()/3; }
  void computeNormals() {
    for (auto& n : nrm) n = {0,0,0};
    for (size_t i=0;i<idx.size();i+=3){
      V3 a=pos[idx[i]], b=pos[idx[i+1]], c=pos[idx[i+2]];
      V3 n = cross(b-a, c-a); // area weighted
      for (int k=0;k<3;k++) nrm[idx[i+k]] = nrm[idx[i+k]] + n;
    }
    for (auto& n : nrm) n = norm(n);
  }
};

// Oriented box. axes A[0..2] must be right-handed orthonormal.
inline void addBox(Mesh& m, V3 c, V3 A0, V3 A1, V3 A2, V3 h, V3 tint={1,1,1}) {
  V3 A[3]={A0,A1,A2}; float H[3]={h.x,h.y,h.z};
  for (int i=0;i<3;i++) for (int s=-1;s<=1;s+=2) {
    int j=(i+1)%3,k=(i+2)%3;
    V3 n=A[i]*(float)s;
    V3 p00=c+n*H[i]-A[j]*H[j]-A[k]*H[k];
    V3 p10=c+n*H[i]+A[j]*H[j]-A[k]*H[k];
    V3 p11=c+n*H[i]+A[j]*H[j]+A[k]*H[k];
    V3 p01=c+n*H[i]-A[j]*H[j]+A[k]*H[k];
    int a=m.addV(p00,tint),b=m.addV(p10,tint),cc=m.addV(p11,tint),d=m.addV(p01,tint);
    if (s>0) m.quad(a,b,cc,d); else m.quad(a,d,cc,b);
  }
}
inline void addBoxAA(Mesh& m, V3 c, V3 h, V3 tint={1,1,1}) { addBox(m,c,{1,0,0},{0,1,0},{0,0,1},h,tint); }

// Frame on a surface: W = normal, V = "up" tangent, U = V x ... (U x V = W)
struct Frame { V3 U,V,W; };
inline Frame makeFrame(V3 N, float rollRad=0.f, V3 up={0,1,0}) {
  V3 W=norm(N);
  V3 T=up-W*dot(up,W);
  if (len(T)<1e-4f) T=V3{1,0,0}-W*dot(V3{1,0,0},W);
  T=norm(T);
  V3 U=norm(cross(T,W));
  float c=std::cos(rollRad), s=std::sin(rollRad);
  V3 U2=U*c+T*s, V2=T*c-U*s;
  return {U2,V2,W};
}

// Closed capped tube along a polyline with radius per sample. rings: S sides.
inline void addTube(Mesh& m, const std::vector<V3>& P, const std::vector<float>& R, int S, V3 tint={1,1,1}) {
  int n=(int)P.size();
  std::vector<V3> T(n);
  for (int i=0;i<n;i++){ V3 a=P[std::max(0,i-1)], b=P[std::min(n-1,i+1)]; T[i]=norm(b-a); }
  V3 u = std::fabs(T[0].x)<0.9f? V3{1,0,0}:V3{0,0,1};
  u = norm(u - T[0]*dot(u,T[0]));
  std::vector<std::vector<int>> ring(n, std::vector<int>(S));
  std::vector<V3> Us(n);
  for (int i=0;i<n;i++){
    if (i>0){ u = u - T[i]*dot(u,T[i]); u=norm(u); }
    Us[i]=u;
    V3 v=cross(T[i],u);
    for (int k=0;k<S;k++){
      float a=2.f*(float)M_PI*k/S;
      V3 p=P[i]+(u*std::cos(a)+v*std::sin(a))*R[i];
      ring[i][k]=m.addV(p,tint);
    }
  }
  for (int i=0;i<n-1;i++) for (int k=0;k<S;k++){
    int k2=(k+1)%S;
    // u x v = T direction; ring ccw about T; outward normal for (a,b,c) order below
    m.quad(ring[i][k],ring[i][k2],ring[i+1][k2],ring[i+1][k]);
  }
  // caps (duplicate verts for flat shading)
  for (int e=0;e<2;e++){
    int i = e==0?0:n-1;
    V3 v=cross(T[i],Us[i]);
    int c=m.addV(P[i],tint);
    std::vector<int> r(S);
    for (int k=0;k<S;k++){ float a=2.f*(float)M_PI*k/S; r[k]=m.addV(P[i]+(Us[i]*std::cos(a)+v*std::sin(a))*R[i],tint); }
    for (int k=0;k<S;k++){ int k2=(k+1)%S; if(e==0) m.tri(c,r[k2],r[k]); else m.tri(c,r[k],r[k2]); }
  }
}

// Straight cylinder between two points (closed)
inline void addCyl(Mesh& m, V3 a, V3 b, float r0, float r1, int S, V3 tint={1,1,1}) {
  addTube(m,{a,b},{r0,r1},S,tint);
}
