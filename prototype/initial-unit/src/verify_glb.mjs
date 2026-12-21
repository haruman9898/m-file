import { createRequire } from 'module'; const require = createRequire('/opt/node22/lib/node_modules/'); const { chromium } = require('playwright');
import fs from 'fs';
const PORT = process.env.PORT || 8791; const ROOT = 'initial-unit'; const OUT = process.env.OUT; fs.mkdirSync(OUT + '/shots', { recursive: true });
const sets = [['output', 'primary'], ['output/variant_master', 'variant']]; const files = ['head', 'torso', 'arm_R', 'arm_L', 'legs', 'unit_assembled']; const res = {};
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
for (const [dir, tag] of sets) for (const f of files) for (const view of (f === 'unit_assembled' ? ['front', 'top'] : ['front'])) {
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 }); const errs = [];
  p.on('console', m => { if (['error', 'warning'].includes(m.type())) errs.push(m.text().slice(0, 200)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
  await p.goto(`http://127.0.0.1:${PORT}/${ROOT}/src/verify.html?glb=/${ROOT}/${dir}/${f}.glb&view=${view}`);
  try { await p.waitForFunction('window.__result', null, { timeout: 30000 }); } catch (e) { errs.push('timeout'); }
  const r = await p.evaluate('window.__result') || { ok: false }; r.pageErrs = errs; res[`${tag}/${f}/${view}`] = r;
  await p.screenshot({ path: `${OUT}/shots/${tag}_${f}_${view}.png` }); await p.close();
}
await b.close(); fs.writeFileSync(OUT + '/verify_result.json', JSON.stringify(res, null, 1));
for (const [k, v] of Object.entries(res)) console.log(k, 'ok=' + v.ok, 'meshes=' + v.meshes, 'tris=' + v.tris, 'errs=' + (v.errs?.length || 0) + '/' + (v.pageErrs?.length || 0), v.size ? 'size=' + v.size : '');
