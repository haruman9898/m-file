"""次の機体のフォルダを作る: python scripts/new_unit.py <名前> <全身GLB> [4面図]
unit01 の rig_spec を下書きにする。関節・区切り(regions)・closeups は unit01 の値なので測り直す。"""
import json,os,shutil,sys
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
name,glb=sys.argv[1],sys.argv[2];ref=sys.argv[3] if len(sys.argv)>3 else None
U=os.path.join(P,'units',name)
if os.path.exists(U): sys.exit(f'ERROR すでにある: {U}')
S=json.load(open(os.path.join(P,'rig_spec.json'),encoding='utf-8'))
os.makedirs(U+'/input');shutil.copy(glb,U+'/input/raw.glb')
S['source'].update(glb='input/raw.glb',ref='',mirror_plane_x=0.0)
if ref:
    e=os.path.splitext(ref)[1];shutil.copy(ref,U+'/input/4view'+e)
S['rebuild']=[];S.pop('ref_views',None)
json.dump(S,open(U+'/rig_spec.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('作成',U,'\n次: rig_spec.json の mirror_plane_x / joints / regions を直して bash scripts/build.sh units/'+name+' rig')
if ref: print('4面図は ref_views(切り出し位置)を書いてから source.ref =',f'"input/4view{e}"')
