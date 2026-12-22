"""元の4面図と、書き出した部位GLBを同じ向き・同じ高さで並べる(工程5)
python compare.py --parts out/high --spec rig_spec.json --ref input/unit01_4view.jpg --outdir out_dir
図の切り出し位置は rig_spec.json の ref_views(図の並び順)
"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from PIL import Image,ImageDraw,ImageFilter,ImageChops
a=args('parts','spec','ref','outdir',raw='');S=json.load(open(a.spec,encoding='utf-8'));H=S['height'];V=S['ref_views']
bpy.ops.wm.read_factory_settings(use_empty=True)
for n,P in S['parts'].items():
    old=set(bpy.context.scene.objects);bpy.ops.import_scene.gltf(filepath=os.path.join(a.parts,n+'.glb'))
    for o in set(bpy.context.scene.objects)-old:
        if o.type=='MESH': o.location=bl(S['joints'][P['bone']])
setup_render(800,1200,H)
sc=bpy.context.scene;sc.render.film_transparent=True
ref=Image.open(a.ref).convert('RGB');ppm=1200/(H*1.08);k=H*ppm/(V['foot_y']-V['head_y']);foot=600+H/2*ppm
bg=ref.getpixel((5,5))
pairs=[];overs=[];crops={}
for name,az,cx in V['views']:
    shot(f'{a.outdir}/{name}.png',az,(0,0,H/2))
    r=ref.resize((round(ref.width*k),round(ref.height*k)),Image.LANCZOS)
    m=Image.open(f'{a.outdir}/{name}.png').convert('RGBA')
    # 横位置は輪郭の左右端の中央で合わせる
    x0=round((cx-V['half_width'])*k);win=r.crop((x0,0,round((cx+V['half_width'])*k),r.height))
    diff=ImageChops.difference(win,Image.new('RGB',win.size,bg)).convert('L').point(lambda v:255 if v>24 else 0).filter(ImageFilter.MedianFilter(5))
    rb=diff.getbbox();mb=m.split()[3].point(lambda v:255 if v>127 else 0).getbbox()
    px=round((mb[0]+mb[2])/2-(x0+(rb[0]+rb[2])/2))
    crop=Image.new('RGB',(800,1200),bg);crop.paste(r.crop((x0,0,x0+win.width,r.height)),(px+x0,round(foot-V['foot_y']*k)))
    crops[name]=(px,crop)
    mm=Image.new('RGB',(800,1200),bg);mm.paste(m,(0,0),m)
    pair=Image.new('RGB',(1600,1200),bg);pair.paste(crop,(0,0));pair.paste(mm,(800,0))
    d=ImageDraw.Draw(pair);d.text((10,10),name+' / ref',fill=(0,0,0));d.text((810,10),name+' / model',fill=(0,0,0));d.line([(800,0),(800,1200)],fill=(80,80,80),width=2)
    pairs.append(pair)
    # モデルの輪郭(赤)を図に重ねる
    al=m.split()[3].point(lambda v:255 if v>127 else 0)
    edge=ImageChops.difference(al.filter(ImageFilter.MaxFilter(3)),al.filter(ImageFilter.MinFilter(3)))
    o=crop.copy();o.paste((230,20,20),(0,0),edge);overs.append(o)
s=Image.new('RGB',(3200,2400))
for i,p in enumerate(pairs): s.paste(p,((i%2)*1600,(i//2)*1200))
s.save(f'{a.outdir}/compare_side_by_side.png')
s=Image.new('RGB',(3200,1200))
for i,o in enumerate(overs): s.paste(o,(i*800,0))
s.save(f'{a.outdir}/compare_outline.png')

if a.raw:   # 細部の比較: 図 / 3D生成直後 / 加工後
    for o in [o for o in sc.objects if o.type=='MESH']: bpy.data.objects.remove(o)
    old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=a.raw)
    o=[o for o in set(sc.objects)-old if o.type=='MESH'][0]
    P=np.array([(o.matrix_world@v.co)[:] for v in o.data.vertices]);lo,hi=P.min(0),P.max(0);f=H/(hi[2]-lo[2])
    o.data.transform(mathutils.Matrix.Scale(f,4)@mathutils.Matrix.Translation((-S['source']['mirror_plane_x'],-(lo[1]+hi[1])/2,-lo[2]))@o.matrix_world)
    o.matrix_world=mathutils.Matrix()
    raws={}
    for name,az,cx in V['views']:
        shot(f'{a.outdir}/raw_{name}.png',az,(0,0,H/2))
        m=Image.open(f'{a.outdir}/raw_{name}.png').convert('RGBA');im=Image.new('RGB',(800,1200),bg);im.paste(m,(0,0),m);raws[name]=im
    rows=[]
    for label,view,box in V['details']:
        w,h=box[2]-box[0],box[3]-box[1];W=420;Hh=round(h*W/w)
        row=Image.new('RGB',(W*3+20,Hh),(90,90,90))
        m=Image.open(f'{a.outdir}/{view}.png').convert('RGBA');mm=Image.new('RGB',(800,1200),bg);mm.paste(m,(0,0),m)
        for i,im in enumerate((crops[view][1],raws[view],mm)): row.paste(im.crop(box).resize((W,Hh),Image.LANCZOS),(i*(W+10),0))
        d=ImageDraw.Draw(row);d.text((8,8),label+': ref | generated | final',fill=(0,0,0));rows.append(row)
    s=Image.new('RGB',(rows[0].width,sum(r.height+10 for r in rows)),(40,40,40));y=0
    for r in rows: s.paste(r,(0,y));y+=r.height+10
    s.save(f'{a.outdir}/compare_detail.png')
