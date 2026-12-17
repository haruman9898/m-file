import numpy as np, json, sys
from PIL import Image
sys.argv=['x']; exec(open('/home/user/m-file/prototype/player-rebuild/src/review_measure.py').read().split("res={}")[0])
res={}
for v in ['front','right','back','left']:
    a=Image.open(B+f'renders/review/_raw/trellis_{v}_raw.png').convert('RGBA'); bgc=Image.new('RGBA',a.size,'white'); bgc.alpha_composite(a); bgc.convert('RGB').save(B+f'renders/review/trellis_{v}_white.png')
    T=load(B+f'renders/review/trellis_{v}_white.png'); tm=np.asarray(a)[...,3]>128
    ref=load(B+f'input/{v}.png'); rg=lum(ref); rm=ero(dil(rg<0.58,3),3)
    N=load(B+f'renders/{v}_white.png'); nm=np.asarray(Image.open(B+f'renders/_raw/{v}_mat_raw.png').convert('RGBA'))[...,3]>128
    # シルエットIoU
    res[v]={'iou_new':float((rm&nm).sum()/(rm|nm).sum()),'iou_trellis':float((rm&tm).sum()/(rm|tm).sum())}
    for r,b in REG[v].items():
        bm=boxmask(rg.shape,b); a_=rm&bm
        ai=ero(a_,6)&bm
        o={}
        for nme,img,m in (('new',N,nm),('trellis',T,tm)):
            mi=ero(m&bm,6)&bm
            o[nme]={'dark':float((lum(img)[m&bm]<0.3).mean()),'edge':float((sobel(blur(lum(img)))[mi]>0.05).mean()),'lstd':localstd(lum(img),mi),
                    'iou_part':float(((rm&bm)&(m&bm)).sum()/max(((rm&bm)|(m&bm)).sum(),1))}
        o['ref']={'dark':float((rg[a_]<0.3).mean()),'edge':float((sobel(blur(rg))[ai]>0.05).mean()),'lstd':localstd(rg,ai)}
        res[v][r]=o
    W=560;H=1120
    s=Image.new('RGB',(W*3,H),'white')
    for i,p in enumerate([B+f'input/{v}.png',B+f'renders/{v}_white.png',B+f'renders/review/trellis_{v}_white.png']): s.paste(Image.open(p).convert('RGB').resize((W,H)),(i*W,0))
    s.save(B+f'renders/review/cmp_trellis_{v}.png')
json.dump(res,open(B+'output/review_trellis_round4.json','w'),indent=1)
for v,d in res.items():
    print(v,'IoU new %.3f trellis %.3f'%(d['iou_new'],d['iou_trellis']))
    for r,o in d.items():
        if isinstance(o,dict): print(' ',r,'partIoU n/t %.2f/%.2f'%(o['new']['iou_part'],o['trellis']['iou_part']),'dark r/n/t %.2f %.2f %.2f'%(o['ref']['dark'],o['new']['dark'],o['trellis']['dark']),'edge %.2f %.2f %.2f'%(o['ref']['edge'],o['new']['edge'],o['trellis']['edge']),'lstd %.3f %.3f %.3f'%(o['ref']['lstd'],o['new']['lstd'],o['trellis']['lstd']))
