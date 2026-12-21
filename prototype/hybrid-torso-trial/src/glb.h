// Self-written GLB (glTF 2.0 binary) writer. No external libraries.
#pragma once
#include "geom.h"
#include <cstdio>
#include <sstream>
#include <fstream>

struct MatDef { const char* name; float r,g,b; float metal, rough; };

inline bool writeGLB(const std::string& path, const std::vector<Mesh*>& meshes, const std::vector<MatDef>& mats) {
  std::vector<unsigned char> bin;
  auto pad4=[&](){ while(bin.size()%4) bin.push_back(0); };
  std::ostringstream bv, ac, ms, nd;
  int bvN=0, acN=0;
  auto addBV=[&](const void* d,size_t n,int target){
    pad4(); size_t off=bin.size();
    bin.insert(bin.end(),(const unsigned char*)d,(const unsigned char*)d+n);
    if(bvN) bv<<","; bv<<"{\"buffer\":0,\"byteOffset\":"<<off<<",\"byteLength\":"<<n<<",\"target\":"<<target<<"}";
    return bvN++;
  };
  auto addAC=[&](int bvi,int ctype,int count,const char* type,const std::string& mm){
    if(acN) ac<<","; ac<<"{\"bufferView\":"<<bvi<<",\"componentType\":"<<ctype<<",\"count\":"<<count<<",\"type\":\""<<type<<"\""<<mm<<"}";
    return acN++;
  };
  for (size_t mi=0; mi<meshes.size(); mi++) {
    Mesh& m=*meshes[mi];
    float mn[3]={1e9,1e9,1e9}, mx[3]={-1e9,-1e9,-1e9};
    for (auto& p: m.pos){ float q[3]={p.x,p.y,p.z}; for(int k=0;k<3;k++){mn[k]=std::min(mn[k],q[k]);mx[k]=std::max(mx[k],q[k]);} }
    char buf[256]; snprintf(buf,sizeof buf,",\"min\":[%g,%g,%g],\"max\":[%g,%g,%g]",mn[0],mn[1],mn[2],mx[0],mx[1],mx[2]);
    int b0=addBV(m.pos.data(), m.pos.size()*12, 34962);
    int b1=addBV(m.nrm.data(), m.nrm.size()*12, 34962);
    int b2=addBV(m.col.data(), m.col.size()*12, 34962);
    int b3=addBV(m.idx.data(), m.idx.size()*4, 34963);
    int a0=addAC(b0,5126,(int)m.pos.size(),"VEC3",buf);
    int a1=addAC(b1,5126,(int)m.nrm.size(),"VEC3","");
    int a2=addAC(b2,5126,(int)m.col.size(),"VEC3","");
    int a3=addAC(b3,5125,(int)m.idx.size(),"SCALAR","");
    if(mi) ms<<",";
    ms<<"{\"name\":\""<<m.name<<"\",\"primitives\":[{\"attributes\":{\"POSITION\":"<<a0<<",\"NORMAL\":"<<a1<<",\"COLOR_0\":"<<a2<<"},\"indices\":"<<a3<<",\"material\":"<<mi<<",\"mode\":4}]}";
    if(mi) nd<<",";
    nd<<"{\"name\":\""<<m.name<<"\",\"mesh\":"<<mi<<"}";
  }
  std::ostringstream mt;
  for (size_t i=0;i<mats.size();i++){
    if(i) mt<<",";
    mt<<"{\"name\":\""<<mats[i].name<<"\",\"pbrMetallicRoughness\":{\"baseColorFactor\":["<<mats[i].r<<","<<mats[i].g<<","<<mats[i].b<<",1],\"metallicFactor\":"<<mats[i].metal<<",\"roughnessFactor\":"<<mats[i].rough<<"}}";
  }
  std::ostringstream sc; for(size_t i=0;i<meshes.size();i++){ if(i) sc<<","; sc<<i; }
  std::ostringstream js;
  js<<"{\"asset\":{\"version\":\"2.0\",\"generator\":\"cpp-head-trial\"},\"scene\":0,\"scenes\":[{\"nodes\":["<<sc.str()<<"]}],\"nodes\":["<<nd.str()
    <<"],\"meshes\":["<<ms.str()<<"],\"materials\":["<<mt.str()<<"],\"buffers\":[{\"byteLength\":"<<bin.size()
    <<"}],\"bufferViews\":["<<bv.str()<<"],\"accessors\":["<<ac.str()<<"]}";
  std::string j=js.str(); while(j.size()%4) j.push_back(' ');
  pad4();
  uint32_t total=12+8+(uint32_t)j.size()+8+(uint32_t)bin.size();
  std::ofstream f(path,std::ios::binary); if(!f) return false;
  auto w32=[&](uint32_t v){ f.write((const char*)&v,4); };
  w32(0x46546C67); w32(2); w32(total);
  w32((uint32_t)j.size()); w32(0x4E4F534A); f.write(j.data(),j.size());
  w32((uint32_t)bin.size()); w32(0x004E4942); f.write((const char*)bin.data(),bin.size());
  return true;
}
