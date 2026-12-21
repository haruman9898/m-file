import sys, os, subprocess, numpy as np
sys.path.insert(0,'tools')
from PIL import Image
# views: name -> (yaw, pitch, zoom, centre(model coords))
VIEWS={'front':(0,0,1,(0,0.25,0)),'right':(-90,0,1,(0,0.25,-0.0)),'back':(180,0,1,(0,0.25,0)),'left':(90,0,1,(0,0.25,0)),
       'q_front34':(-34,8,1,(0,0.25,0)),'q_back34':(180+34,8,1,(0,0.25,0)),'close_face':(-20,5,2.4,(0.0,0.35,0.15)),'close_neck':(150,5,2.2,(0,-0.02,-0.15))}
def render(mesh,tex,prefix,views=None,W=900,H=1000,s0=900.0,ss=2):
    views=views or list(VIEWS)
    for n in views:
        yaw,pit,zm,c=VIEWS[n]; y=np.radians(yaw); p=np.radians(pit)
        D=np.array([np.sin(y)*np.cos(p),np.sin(p),np.cos(y)*np.cos(p)]); R=np.array([np.cos(y),0,-np.sin(y)]); U=np.cross(D,R); c=np.array(c)
        s=s0*zm; cx=W/2-s*(c@R); ry=H/2+s*(c@U)
        a=['./rast',mesh,f'{prefix}_{n}',str(W),str(H),str(cx),str(ry),str(s),str(yaw),str(pit),str(ss)]
        if tex: a+=[tex[0],str(tex[1]),str(tex[2])]
        env=dict(os.environ,KY='1'); subprocess.run(a,check=True,env=env)
def compose(prefix,n,bg,W=900,H=1000):
    r=np.fromfile(f'{prefix}_{n}.rgba',np.uint8).reshape(H,W,4).astype(np.float32); al=r[...,3:]/255.
    return Image.fromarray((r[...,:3]*al+np.array(bg,np.float32)*(1-al)+0.5).astype(np.uint8))
if __name__=='__main__':
    mesh,texf,prefix=sys.argv[1:4]
    tex=None if texf=='none' else (texf,2550,967)
    render(mesh,tex,prefix)
