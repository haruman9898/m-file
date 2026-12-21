// Software rasteriser for hybrid-head-trial. Reads mesh dump (mesh.bin), renders an orthographic view in
// source-image pixel coordinates.  col = cx + s*(P.R), row = ry - s*(P.U), depth = P.D (toward camera).
// usage: rast mesh.bin out_prefix W H cx ry s yawDeg pitchDeg ss [tex.rgb texW texH]
// outputs: prefix.ids (int32 mesh, int32 tri, f32 b1, f32 b2, f32 depth per px; only ss==1), prefix.rgba (W*H*4 u8, shaded)
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <string>
#include <algorithm>
#include <cstdint>
using namespace std;
struct M { char name[32]; int nv,nt; float col[3],metal,rough; int hasTex; vector<float> pos,nrm,col3,uv; vector<int> idx; };
int main(int argc,char**argv){
  if(argc<11){fprintf(stderr,"args\n");return 1;}
  FILE*f=fopen(argv[1],"rb"); int nm; fread(&nm,4,1,f); vector<M> ms(nm);
  for(auto&m:ms){ fread(m.name,32,1,f); fread(&m.nv,4,1,f); fread(&m.nt,4,1,f); fread(m.col,12,1,f); fread(&m.metal,4,1,f); fread(&m.rough,4,1,f); fread(&m.hasTex,4,1,f);
    m.pos.resize(m.nv*3); m.nrm.resize(m.nv*3); m.col3.resize(m.nv*3); m.uv.resize(m.nv*2); m.idx.resize(m.nt*3);
    fread(m.pos.data(),4,m.nv*3,f); fread(m.nrm.data(),4,m.nv*3,f); fread(m.col3.data(),4,m.nv*3,f); fread(m.uv.data(),4,m.nv*2,f); fread(m.idx.data(),4,m.nt*3,f); }
  fclose(f);
  string pre=argv[2]; int W=atoi(argv[3]),H=atoi(argv[4]); float cx=atof(argv[5]),ry=atof(argv[6]),s=atof(argv[7]),yaw=atof(argv[8])*M_PI/180,pit=atof(argv[9])*M_PI/180; int ss=atoi(argv[10]);
  vector<unsigned char> tex; int TW=0,TH=0;
  if(argc>=14){ TW=atoi(argv[12]);TH=atoi(argv[13]); tex.resize(TW*TH*3); FILE*t=fopen(argv[11],"rb"); fread(tex.data(),1,tex.size(),t); fclose(t);}
  float D[3]={sinf(yaw)*cosf(pit),sinf(pit),cosf(yaw)*cosf(pit)}; float R[3]={cosf(yaw),0,-sinf(yaw)};
  float U[3]={D[1]*R[2]-D[2]*R[1],D[2]*R[0]-D[0]*R[2],D[0]*R[1]-D[1]*R[0]};
  int w=W*ss,h=H*ss; float S=s*ss; float KY=getenv("KY")?atof(getenv("KY")):1.f;
  vector<float> zb(w*h,-1e9f); vector<int> mid(w*h,-1),tid(w*h,-1); vector<float> B1(w*h),B2(w*h);
  float L1[3]={-0.35f,0.7f,0.62f}; float l=sqrtf(L1[0]*L1[0]+L1[1]*L1[1]+L1[2]*L1[2]); for(auto&v:L1)v/=l;
  vector<float> shade(w*h*3,0);
  for(int mi=0;mi<nm;mi++){ auto&m=ms[mi];
    vector<float> sx(m.nv),sy(m.nv),sz(m.nv);
    for(int i=0;i<m.nv;i++){ float*p=&m.pos[i*3]; sx[i]=cx*ss+S*(p[0]*R[0]+p[1]*R[1]+p[2]*R[2]); sy[i]=ry*ss-KY*S*(p[0]*U[0]+p[1]*U[1]+p[2]*U[2]); sz[i]=p[0]*D[0]+p[1]*D[1]+p[2]*D[2]; }
    for(int t=0;t<m.nt;t++){ int a=m.idx[t*3],b=m.idx[t*3+1],c=m.idx[t*3+2];
      float x0=min({sx[a],sx[b],sx[c]}),x1=max({sx[a],sx[b],sx[c]}),y0=min({sy[a],sy[b],sy[c]}),y1=max({sy[a],sy[b],sy[c]});
      int ix0=max(0,(int)floorf(x0)),ix1=min(w-1,(int)ceilf(x1)),iy0=max(0,(int)floorf(y0)),iy1=min(h-1,(int)ceilf(y1)); if(ix1<ix0||iy1<iy0)continue;
      float den=(sy[b]-sy[c])*(sx[a]-sx[c])+(sx[c]-sx[b])*(sy[a]-sy[c]); if(fabsf(den)<1e-9f)continue;
      for(int y=iy0;y<=iy1;y++)for(int x=ix0;x<=ix1;x++){ float X=x+0.5f,Y=y+0.5f;
        float w0=((sy[b]-sy[c])*(X-sx[c])+(sx[c]-sx[b])*(Y-sy[c]))/den, w1=((sy[c]-sy[a])*(X-sx[c])+(sx[a]-sx[c])*(Y-sy[c]))/den, w2=1-w0-w1;
        if(w0<-1e-5f||w1<-1e-5f||w2<-1e-5f)continue; float Z=w0*sz[a]+w1*sz[b]+w2*sz[c]; int k=y*w+x; if(Z<=zb[k])continue;
        zb[k]=Z; mid[k]=mi; tid[k]=t; B1[k]=w1; B2[k]=w2;
        // shade
        float n[3]; for(int q=0;q<3;q++) n[q]=w0*m.nrm[a*3+q]+w1*m.nrm[b*3+q]+w2*m.nrm[c*3+q];
        float nl=sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2])+1e-9f; for(auto&v:n)v/=nl;
        float c3[3];
        if(m.hasTex&&TW){ float u=w0*m.uv[a*2]+w1*m.uv[b*2]+w2*m.uv[c*2], v=w0*m.uv[a*2+1]+w1*m.uv[b*2+1]+w2*m.uv[c*2+1];
          float fx=u*TW-0.5f,fy=v*TH-0.5f; int xi=(int)floorf(fx),yi=(int)floorf(fy); float tx=fx-xi,ty=fy-yi;
          for(int q=0;q<3;q++){ auto g=[&](int xx,int yy){ xx=min(TW-1,max(0,xx));yy=min(TH-1,max(0,yy)); return tex[(yy*TW+xx)*3+q]/255.f; };
            float v00=g(xi,yi),v10=g(xi+1,yi),v01=g(xi,yi+1),v11=g(xi+1,yi+1); float cc=(v00*(1-tx)+v10*tx)*(1-ty)+(v01*(1-tx)+v11*tx)*ty; c3[q]=powf(cc,2.2f)*1.0f; }
        } else for(int q=0;q<3;q++) c3[q]=m.col[q]*(w0*m.col3[a*3+q]+w1*m.col3[b*3+q]+w2*m.col3[c*3+q]);
        float nd=max(0.f,n[0]*D[0]+n[1]*D[1]+n[2]*D[2]); float nl1=max(0.f,n[0]*L1[0]+n[1]*L1[1]+n[2]*L1[2]);
        // textured: texture already has painted shading -> mostly unlit; flat colours: lambert
        float lit = (m.hasTex&&TW)? (0.80f+0.20f*nd) : (0.25f+0.65f*nl1+0.25f*nd);
        for(int q=0;q<3;q++) shade[k*3+q]=c3[q]*lit;
      }
    }
  }
  if(ss==1){ FILE*o=fopen((pre+".ids").c_str(),"wb"); for(int k=0;k<w*h;k++){ int32_t a=mid[k],b=tid[k]; float c1=B1[k],c2=B2[k],z=zb[k]; fwrite(&a,4,1,o);fwrite(&b,4,1,o);fwrite(&c1,4,1,o);fwrite(&c2,4,1,o);fwrite(&z,4,1,o);} fclose(o); }
  vector<unsigned char> out(W*H*4);
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){ float acc[3]={0,0,0},al=0; for(int dy=0;dy<ss;dy++)for(int dx=0;dx<ss;dx++){ int k=(y*ss+dy)*w+x*ss+dx; if(mid[k]>=0){ al+=1; for(int q=0;q<3;q++)acc[q]+=shade[k*3+q]; } }
    int o=(y*W+x)*4; if(al>0){ for(int q=0;q<3;q++){ float v=acc[q]/al; v=v<=0.0031308f?12.92f*v:1.055f*powf(v,1/2.4f)-0.055f; out[o+q]=(unsigned char)max(0.f,min(255.f,v*255+0.5f)); } } else {out[o]=out[o+1]=out[o+2]=0;} out[o+3]=(unsigned char)(255*al/(ss*ss)); }
  FILE*o=fopen((pre+".rgba").c_str(),"wb"); fwrite(out.data(),1,out.size(),o); fclose(o);
  return 0; }
