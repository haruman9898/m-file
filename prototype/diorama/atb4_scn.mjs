// ATB4 シナリオ検証。デバッグ用に __game.killPart / G.pg の直接書き換えを使う(該当箇所は結果mdに明記)。
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const PORT = process.env.PORT || 8784;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const errs = [];
async function open(qs) {
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
  p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
  await p.goto(`http://127.0.0.1:${PORT}/index.html?${qs}`); await p.waitForFunction('window.__ready', null, { timeout: 90000 }); return p;
}
const out = {};
// ---- A: 脚の破壊本数と 武器ゲージ速度 / 巨人の移動速度 ----
{
  const p = await open('speed=2&seed=1&t_startWait=99999&t_stagger=0&notilt=1');
  const rows = [];
  const LEG = ['legFL', 'legFR', 'legBL', 'legBR'];
  for (let k = 0; k <= 4; k++) {
    if (k > 0) await p.evaluate(id => __game.killPart(id), LEG[k - 1]);   // デバッグ破壊
    await p.evaluate(() => { const G = __game.G; for (const id of ['turret', 'gatling', 'missile']) { G.pg[id] = 0.02; G.casting[id] = 0; } __dbg.garm.group.position.z = -12; __dbg.garm.group.position.x = -1.5; });
    const s0 = await p.evaluate(() => ({ t: __game.G.__t, pg: { ...__game.G.pg }, gz: __dbg.garm.group.position.z }));
    const sp = []; const t0 = Date.now(); let pgLast = null, tLast = null;
    while (Date.now() - t0 < 2500) { const q = await p.evaluate(() => ({ t: __game.G.__t, sp: __game.G.speed, pg: { ...__game.G.pg }, cast: Object.values(__game.G.casting).some(v => v > 0) })); if (!q.cast) { if (q.sp) sp.push(Math.abs(q.sp)); pgLast = q.pg; tLast = q.t; } await p.waitForTimeout(80); }
    const dt = tLast - s0.t; const rate = {}; for (const id of ['turret', 'gatling', 'missile']) rate[id] = (pgLast[id] - s0.pg[id]) / dt;
    sp.sort((a, b) => a - b); const vmed = sp.length ? sp[sp.length >> 1] : 0;
    rows.push({ legsDead: k, dt: +dt.toFixed(2), rate, speed: vmed, rateMul: await p.evaluate(() => __game.G.rateMul) });
  }
  const per = { turret: 14, gatling: 12, missile: 17 };
  rows.forEach(r => { r.gaugeRatio = Object.fromEntries(Object.keys(per).map(id => [id, +(r.rate[id] * per[id]).toFixed(3)])); r.speedRatio = +(r.speed / rows[0].speed).toFixed(3); });
  out.A_legs = rows.map(r => ({ legsDead: r.legsDead, rateMul: r.rateMul, gaugeRatio_vs_base: r.gaugeRatio, giantSpeed: +r.speed.toFixed(3), speedRatio: r.speedRatio, sampledGameSec: r.dt }));
  await p.close();
}
// ---- B: 武器破壊で予兆取り消し + 行が消える / C: 全武器破壊で攻撃不能 ----
for (const id of ['turret', 'gatling', 'missile']) {
  const p = await open('speed=2&seed=2&t_startWait=99999&t_stagger=0&notilt=1');
  await p.evaluate(id => { __game.G.pg[id] = 0.999; }, id);
  await p.waitForFunction(id => __game.teles.some(t => t.owner === id), id, { timeout: 30000 });
  if (id === 'gatling') await p.waitForFunction(() => __game.teles.some(t => t.owner === 'gatling' && t.fire > 0), null, { timeout: 30000 }); else await p.waitForTimeout(500);
  const before = await p.evaluate(id => ({ teles: __game.teles.filter(t => t.owner === id).map(t => ({ done: t.done, fire: t.fire || 0 })), casting: __game.G.casting[id], rowDisp: getComputedStyle(document.querySelector(`#gc .pt[data-id=${id}]`)).display }), id);
  const nLogBefore = await p.evaluate(() => __game.log.length);
  await p.evaluate(id => { __game.G.hp[id] = 0; __game.killPart(id); }, id);   // デバッグ破壊
  await p.waitForTimeout(300);
  const after = await p.evaluate(([id, n]) => ({ teles: __game.teles.filter(t => t.owner === id).length, casting: __game.G.casting[id], rowDisp: getComputedStyle(document.querySelector(`#gc .pt[data-id=${id}]`)).display, newLog: __game.log.slice(n).map(l => l.ev + ':' + (l.part || l.src || '')), pg: __game.G.pg[id] }), [id, nLogBefore]);
  const t1 = await p.evaluate(() => __game.G.__t); await p.waitForTimeout(1500);
  const post = await p.evaluate(([id, n]) => ({ t: __game.G.__t, pg: __game.G.pg[id], casting: __game.G.casting[id], impactsFromIt: __game.log.slice(n).filter(l => l.ev === 'impact' && l.src && ({ turret: '榴弾', gatling: 'ガトリング', missile: 'ミサイル' })[id] === l.src).length }), [id, nLogBefore]);
  out['B_cancel_' + id] = { before, after, post };
  await p.close();
}
{
  const p = await open('speed=3&seed=3&t_startWait=99999&t_stagger=0&notilt=1&kill=turret,gatling,missile');
  const hp0 = await p.evaluate(() => __game.units.map(u => u.hp)); await p.waitForTimeout(8000);
  const r = await p.evaluate(() => ({ t: __game.G.__t, casts: __game.log.filter(l => l.ev === 'cast').length, impacts: __game.log.filter(l => l.ev === 'impact').length, hp: __game.units.map(u => u.hp), open: __game.G.open, shutterT: __game.G.shutterT, rows: [...document.querySelectorAll('#gc .pt')].map(e => getComputedStyle(e).display), tl: __game.timeline().length }));
  out.C_all_weapons_dead = { hp0, ...r };
  await p.close();
}
// ---- D: シャッターとコア ----
{
  const p = await open('speed=2&seed=4&t_startWait=99999&t_stagger=0&notilt=1');
  const calc = () => p.evaluate(() => ({ open: +__game.G.open.toFixed(2), tagSR: __game.calcHit('core', 'sr', 70).tag, hDmgSR: +__game.calcHit('core', 'sr', 70).hDmg.toFixed(1) }));
  out.D_closed = await calc();
  await p.evaluate(() => { __game.G.pg.missile = 0.999; }); await p.waitForFunction(() => __game.G.shutterT > 0, null, { timeout: 30000 });
  const lg0 = await p.evaluate(() => __game.log.filter(l => l.ev === 'shutter_open').map(l => ({ t: l.t, dur: l.dur })));
  await p.waitForTimeout(1500); out.D_after_missile_launch = { ...(await calc()), log: lg0 };
  await p.waitForFunction(() => __game.G.shutterT <= 0 && __game.G.open < 0.05, null, { timeout: 60000 }); out.D_closed_again = await calc();
  await p.evaluate(() => { __game.G.pg.gatling = 0.999; });
  await p.waitForFunction(() => __game.teles.some(t => t.owner === 'gatling' && t.fire > 0), null, { timeout: 30000 });
  out.D_during_gat_barrage = await calc();
  await p.waitForFunction(() => __game.G.shutterT > 0, null, { timeout: 30000 }); await p.waitForTimeout(1200); out.D_after_gat_barrage = await calc();
  // ガトリング連続ダメージ: impactログ
  out.E_gatling = await p.evaluate(() => { const L = __game.log; const imp = L.filter(l => l.ev === 'impact' && l.src === 'ガトリング'); return { barrage: L.filter(l => l.ev.startsWith('barrage')), impacts: imp.length, times: imp.map(l => l.t), inside: imp.map(l => l.inside.join('')), hp: __game.units.map(u => u.hp) }; });
  await p.close();
}
// ---- F: 損傷FX同時数(全部位耐久10%) ----
{
  const p = await open('speed=2&seed=5&t_startWait=99999&t_stagger=0&notilt=1&dmg=all:0.1,core:0.1');
  let maxAmb = 0, maxVis = 0; const t0 = Date.now();
  while (Date.now() - t0 < 12000) { const q = await p.evaluate(() => ({ a: __game.ambCount(), v: __dbg.scene.children.filter(o => o.isMesh && o.visible && o.geometry && o.geometry.type === 'IcosahedronGeometry' && o.geometry.parameters.detail === 0 && o.material.transparent).length })); maxAmb = Math.max(maxAmb, q.a); maxVis = Math.max(maxVis, q.v); await p.waitForTimeout(150); }
  out.F_fx = { maxAmbient: maxAmb, maxVisibleFxMeshes: maxVis, cap: 20 };
  await p.close();
}
out.errors = errs;
console.log(JSON.stringify(out, null, 1));
await b.close();
