import json, struct, numpy as np
def load_glb(path):
    d = open(path,'rb').read()
    magic, ver, total = struct.unpack('<III', d[:12])
    assert magic == 0x46546C67 and ver == 2 and total == len(d), "bad GLB header"
    off = 12; js = None; binb = None
    while off < len(d):
        l, t = struct.unpack('<II', d[off:off+8]); chunk = d[off+8:off+8+l]; off += 8 + l
        if t == 0x4E4F534A: js = json.loads(chunk.decode())
        elif t == 0x004E4942: binb = chunk
    def acc(i):
        a = js['accessors'][i]; bv = js['bufferViews'][a['bufferView']]
        n = {'SCALAR':1,'VEC3':3}[a['type']]; dt = {5126:np.float32,5125:np.uint32}[a['componentType']]
        o = bv.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(binb, dtype=dt, count=a['count']*n, offset=o).reshape(-1,n) if n>1 else np.frombuffer(binb, dtype=dt, count=a['count'], offset=o)
    meshes = []
    for node in js['nodes']:
        m = js['meshes'][node['mesh']]; p = m['primitives'][0]
        mat = js['materials'][p['material']]['pbrMetallicRoughness']
        meshes.append(dict(name=m['name'], pos=acc(p['attributes']['POSITION']), nrm=acc(p['attributes']['NORMAL']),
            col=acc(p['attributes']['COLOR_0']), idx=acc(p['indices']).reshape(-1,3),
            base=np.array(mat['baseColorFactor'][:3]), metal=mat['metallicFactor'], rough=mat['roughnessFactor']))
    return js, meshes
