import numpy as np, json, sys, re
sys.argv=['x']
exec(open('/home/user/m-file/prototype/player-rebuild/src/review_measure.py').read().split("res={}")[0])
ov=open('/home/user/m-file/prototype/player-rebuild/src/overlay.py').read()
RG=eval(re.search(r'RG = (\{.*?\n\})\n',ov,re.S).group(1))
SRC={'R11':(B+'renders/v2/_raw/',B+'renders/v2/')}
res=json.load(open(B+'output/review_measure_round10.json'))
for tag,(RAW,D) in SRC.items():
    res[tag]={}
    for v in REG:
        ref=load(B+f'input/{v}.png'); rg=lum(ref); rm=ero(dil(rg<0.58,3),3)
        wm=np.asarray(Image.open(RAW+f'{v}_mat_raw.png').convert('RGBA'))[...,3]>128
        C=lum(load(D+f'{v}_clay.png')); es=sobel(blur(rg)); ec=sobel(blur(C))
        res[tag][v]={'_whole_iou':float((rm&wm).sum()/(rm|wm).sum())}
        for r,b in REG[v].items():
            bm=boxmask(rg.shape,b); a=rm&bm; c=wm&bm; ai=ero(a,6)&bm; ci=ero(c,6)&bm
            res[tag][v][r]={'iou':float((a&c).sum()/max((a|c).sum(),1)),'edge':[float((es[ai]>0.05).mean()),float((ec[ci]>0.05).mean())],'lstd':[localstd(rg,ai),localstd(C,ci)]}
        res[tag][v]['_parts_iou']={}
        for r,boxes in RG[v].items():
            bm=boxmask(rg.shape,tuple(boxes)); a=rm&bm; c=wm&bm
            res[tag][v]['_parts_iou'][r]=float((a&c).sum()/max((a|c).sum(),1))
json.dump(res,open(B+'output/review_measure_round11.json','w'),indent=1)
for tag in res:
    E=[];L=[];I=[]
    for v,d in res[tag].items():
        for r,o in d.items():
            if r.startswith('_'): continue
            E.append(o['edge'][1]/o['edge'][0]); L.append(o['lstd'][1]/o['lstd'][0]); I.append(o['iou'])
    print(tag,'edge %.3f lstd %.3f partIoU %.3f'%(np.mean(E),np.mean(L),np.mean(I)),'whole',[round(d['_whole_iou'],3) for d in res[tag].values()])
print('view part | edge R9 R10 | lstd R9 R10 | iou(review box) R9 R10')
for v in REG:
    for r in REG[v]:
        a=res['R10'][v][r];b=res['R11'][v][r]
        print(v,r,'| %.2f %.2f | %.2f %.2f | %.3f %.3f'%(a['edge'][1]/a['edge'][0],b['edge'][1]/b['edge'][0],a['lstd'][1]/a['lstd'][0],b['lstd'][1]/b['lstd'][0],a['iou'],b['iou']))
print('PART IOU (overlay boxes)')
for v in RG:
    print(v,{r:'%.3f>%.3f'%(res['R10'][v]['_parts_iou'][r],res['R11'][v]['_parts_iou'][r]) for r in RG[v]})
