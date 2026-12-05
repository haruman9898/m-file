import bpy,sys
a=sys.argv[sys.argv.index('--')+1:]; src,dst,ratio=a[0],a[1],float(a[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
n0=n1=0
for o in bpy.data.objects:
    if o.type!='MESH': continue
    f=len(o.data.polygons); n0+=f
    if f>3000:
        m=o.modifiers.new('d','DECIMATE'); m.ratio=ratio; m.use_collapse_triangulate=True
        bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier='d')
    n1+=len(o.data.polygons)
print('faces',n0,'->',n1)
for im in bpy.data.images:
    if im.size[0]>512 and ('normal' in im.name.lower() or 'rough' in im.name.lower() or im.name.endswith('_1') ): im.scale(512,512)
    print(im.name,tuple(im.size))
bpy.ops.export_scene.gltf(filepath=dst,export_format='GLB',export_apply=False,export_image_format='JPEG',export_jpeg_quality=85)
