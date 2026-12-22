// 確認ページ用の簡易サーバー:  node three/serve.mjs [port]  → http://localhost:8080/three/
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary' };
export function serve(port = 0) {
  return new Promise(ok => {
    const s = http.createServer((q, r) => {
      let f = path.join(root, path.normalize(decodeURIComponent(q.url.split('?')[0])));
      if (f.endsWith(path.sep)) f += 'index.html';
      if (!f.startsWith(root + path.sep) || !fs.existsSync(f) || !fs.statSync(f).isFile()) { r.statusCode = 404; return r.end(); }
      r.setHeader('content-type', types[path.extname(f)] ?? 'application/octet-stream');
      fs.createReadStream(f).pipe(r);
    }).listen(port, '127.0.0.1', () => ok(s));
  });
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const s = await serve(Number(process.argv[2] ?? 8080));
  console.log(`http://localhost:${s.address().port}/three/`);
}
