# 4部品の GLB を placement.json に従って 1つの GLB にまとめる（部品ごとのアトラスはそのまま）。
import json, struct, numpy as np, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
CT = {5126: ('<f4', 4), 5125: ('<u4', 4), 5123: ('<u2', 2)}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}

def load(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20+n]); bin_ = b[28+n:]
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; t, s = CT[a['componentType']]; c = NC[a['type']]
        assert v.get('byteStride', s*c) == s*c
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.frombuffer(bin_, t, a['count']*c, off).reshape(a['count'], c)
    prims = []
    for m in j['meshes']:
        for p in m['primitives']:
            at = p['attributes']; mat = j['materials'][p['material']]
            prims.append(dict(name=m.get('name', mat['name']), pos=acc(at['POSITION']).astype(float), nrm=acc(at['NORMAL']).astype(float),
                              uv=acc(at['TEXCOORD_0']), idx=acc(p['indices']).reshape(-1, 3).astype(np.int64),
                              pbr=mat['pbrMetallicRoughness']))
    assert len(j['images']) == 1
    v = j['bufferViews'][j['images'][0]['bufferView']]
    img = bin_[v.get('byteOffset', 0):v.get('byteOffset', 0)+v['byteLength']]
    return prims, img

def rot(pitch, spread):
    a, b = np.radians(pitch), np.radians(spread)
    # pitch > 0 は下端が後ろへ、< 0 は前へ。spread < 0 は下端が -x（右腕の外側）へ。
    Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Rz = np.array([[np.cos(b), -np.sin(b), 0], [np.sin(b), np.cos(b), 0], [0, 0, 1]])
    return Rz @ Rx

def place(cfg, fr):
    k = fr['height_world'] / fr['height_px']
    prims, img = load(cfg['glb'])
    S = np.array(cfg['scale'], float) * k; R = rot(*cfg['rot']); piv = np.array(cfg['pivot'], float)
    rx, ry, rz = cfg['ref']; T = np.array([(rx-fr['x0'])*k, (fr['sole_y']-ry)*k, (rz-fr['z0'])*k])
    for p in prims:
        p['pos'] = ((p['pos'] - piv) * S) @ R.T + T
        n = (p['nrm'] / S) @ R.T; p['nrm'] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return prims, img

def mirror(prims):
    out = []
    for p in prims:
        q = dict(p); q['pos'] = p['pos'] * [-1, 1, 1]; q['nrm'] = p['nrm'] * [-1, 1, 1]; q['idx'] = p['idx'][:, ::-1]; out.append(q)
    return out

def write(path, parts):
    bin_ = bytearray(); bvs, acs, meshes, nodes, mats, images, texs = [], [], [], [], [], [], []; texof = {}
    def bv(b, target=None):
        while len(bin_) % 4: bin_.append(0)
        d = {'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(b)}
        if target: d['target'] = target
        bin_.extend(b); bvs.append(d); return len(bvs)-1
    def ac(arr, ct, typ, target, bounds=False):
        d = {'bufferView': bv(arr.tobytes(), target), 'componentType': ct, 'count': int(arr.size if typ == 'SCALAR' else len(arr)), 'type': typ}
        if bounds: d['min'] = arr.min(0).tolist(); d['max'] = arr.max(0).tolist()
        acs.append(d); return len(acs)-1
    for name, prims, img in parts:
        if img not in texof:
            images.append({'bufferView': bv(img), 'mimeType': 'image/png'}); texs.append({'source': len(images)-1, 'sampler': 0}); texof[img] = len(texs)-1
        t = texof[img]; ps = []; g = gains[name]
        for p in prims:
            a = {'POSITION': ac(p['pos'].astype('<f4'), 5126, 'VEC3', 34962, True), 'NORMAL': ac(p['nrm'].astype('<f4'), 5126, 'VEC3', 34962),
                 'TEXCOORD_0': ac(p['uv'].astype('<f4'), 5126, 'VEC2', 34962)}
            i = ac(p['idx'].astype('<u4'), 5125, 'SCALAR', 34963)
            pbr = p['pbr']
            mats.append({'name': f"{name}_{p['name']}", 'emissiveTexture': {'index': t}, 'emissiveFactor': [round(0.40*g, 3)]*3,
                         'pbrMetallicRoughness': {'baseColorTexture': {'index': t}, 'baseColorFactor': [round(0.64*g, 3)]*3 + [1],
                                                  'metallicFactor': pbr.get('metallicFactor', 0.1), 'roughnessFactor': pbr.get('roughnessFactor', 0.6)}})
            ps.append({'attributes': a, 'indices': i, 'material': len(mats)-1, 'mode': 4})
        meshes.append({'name': name, 'primitives': ps}); nodes.append({'name': name, 'mesh': len(meshes)-1})
    while len(bin_) % 4: bin_.append(0)
    js = {'asset': {'version': '2.0', 'generator': 'hybrid-body-trial'}, 'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes,
          'meshes': meshes, 'materials': mats, 'textures': texs, 'samplers': [{'magFilter': 9729, 'minFilter': 9729, 'wrapS': 33071, 'wrapT': 33071}],
          'images': images, 'buffers': [{'byteLength': len(bin_)}], 'bufferViews': bvs, 'accessors': acs}
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 28+len(j)+len(bin_))); f.write(struct.pack('<II', len(j), 0x4E4F534A)); f.write(j)
        f.write(struct.pack('<II', len(bin_), 0x004E4942)); f.write(bytes(bin_))

cfg = json.load(open('placement.json')); fr = cfg['frame']; placed = {}; parts = []; gains = {}
for name in ('head', 'torso', 'arm_R', 'arm_L', 'legs'):
    c = cfg[name]
    prims, img = (mirror(placed[c['mirror_of']][0]), placed[c['mirror_of']][1]) if 'mirror_of' in c else place(c, fr)
    gains[name] = c.get('gain', cfg.get(c.get('mirror_of', ''), {}).get('gain', 1.0))
    placed[name] = (prims, img); parts.append((name, prims, img))
    P = np.vstack([p['pos'] for p in prims]); print(name, 'min', P.min(0).round(3), 'max', P.max(0).round(3), 'tris', sum(len(p['idx']) for p in prims))
write('output/body.glb', parts)
