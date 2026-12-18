import bpy,sys,json
tag=sys.argv[sys.argv.index('--')+1]; out={}
bpy.ops.wm.open_mainfile(filepath=f'output/rifle_{tag}.blend')
pts=[];emp={}
for o in bpy.data.objects:
    if o.type=='MESH':
        pts+= [[(o.matrix_world@v.co)[i] for i in range(3)] for v in o.data.vertices]
    elif o.type=='EMPTY': emp[o.name]=list(o.matrix_world.translation)
json.dump({'pts':pts,'emp':emp},open(f'/tmp/claude-0/s/581856396414/scratchpad/d2_{tag}.json','w'))
