"""R6(renders/)とv2(renders/v2/)をclay基準で測定。領域箱は review_measure.py と同じ。"""
import numpy as np, json, sys
sys.argv=['x']
exec(open('/home/user/m-file/prototype/player-rebuild/src/review_measure.py').read().split("res={}")[0])
res={}
for tag,D in (('R6',B+'renders/'),('v2',B+'renders/v2/')):
    res[tag]={}
    for v,regs in REG.items():
        ref=load(B+f'input/{v}.png'); rg=lum(ref); rm=ero(dil(rg<0.58,3),3)
        wm=np.asarray(Image.open(D+f'_raw/{v}_mat_raw.png').convert('RGBA'))[...,3]>128
        C=lum(load(D+f'{v}_clay.png')); res[tag][v]={'_whole_iou':float((rm&wm).sum()/(rm|wm).sum())}
        es=sobel(blur(rg)); ec=sobel(blur(C))
        for r,b in regs.items():
            bm=boxmask(rg.shape,b); a=rm&bm; c=wm&bm; ai=ero(a,6)&bm; ci=ero(c,6)&bm
            res[tag][v][r]={'iou':float((a&c).sum()/max((a|c).sum(),1)),'edge':[float((es[ai]>0.05).mean()),float((ec[ci]>0.05).mean())],'lstd':[localstd(rg,ai),localstd(C,ci)],'px':[int(a.sum()),int(c.sum())]}
json.dump(res,open(B+'output/review_measure_round'+__import__('os').environ.get('RND','8')+'.json','w'),indent=1)
import numpy as np
for tag in res:
    E=[];L=[];I=[]
    for v,d in res[tag].items():
        for r,o in d.items():
            if r=='_whole_iou': continue
            E.append(o['edge'][1]/o['edge'][0]); L.append(o['lstd'][1]/o['lstd'][0]); I.append(o['iou'])
    print(tag,'edge ratio %.3f lstd ratio %.3f mean partIoU %.3f'%(np.mean(E),np.mean(L),np.mean(I)),'whole',[round(d['_whole_iou'],3) for d in res[tag].values()])
print('view part  edgeR6 edgev2 | lstdR6 lstdv2 | iouR6 iouv2 (ratios to ref)')
for v in REG:
    for r in REG[v]:
        a=res['R6'][v][r];b=res['v2'][v][r]
        print(v,r,'%.2f %.2f | %.2f %.2f | %.3f %.3f'%(a['edge'][1]/a['edge'][0],b['edge'][1]/b['edge'][0],a['lstd'][1]/a['lstd'][0],b['lstd'][1]/b['lstd'][0],a['iou'],b['iou']))
