import os,re,shutil
R=os.path.dirname(os.path.abspath(__file__));P=os.path.dirname(R);D=R+'/dist';O=P+'/official-3d/dist'
assert os.path.isdir(O),'run official-3d/build.py first'
shutil.rmtree(D,ignore_errors=True);shutil.copytree(O,D);os.remove(D+'/index.html')
m=open(P+'/timemgmt-mock/index.html',encoding='utf-8').read()
a=m.index('function face(m){');b=m.index("encodeURIComponent(svg)}",a)+len("encodeURIComponent(svg)}")
face=m[a:b]
h=open(R+'/xcom.html',encoding='utf-8').read().replace('/*FACE*/',face)
open(D+'/index.html','w',encoding='utf-8').write(h);print('ok')
