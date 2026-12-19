import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto('http://127.0.0.1:8782/index.html?speed=4&seed=5&notilt&dprcap=0.6&t_startWait=0.5&t_legPeriod=900&t_turretPeriod=900&t_corePeriod=900'); await p.waitForFunction('window.__ready', null, { timeout: 60000 });
const cdp = await p.context().newCDPSession(p);
const tapSel = async (sel) => { const r = await p.evaluate(s => { const q = document.querySelector(s).getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]; }, sel); await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: r[0], y: r[1] }] }); await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await p.waitForTimeout(60); };
const snap = () => p.evaluate(() => ({ a: Object.fromEntries(Object.entries(__game.G.armor).map(([k, v]) => [k, Math.round(v)])), h: Object.fromEntries(Object.entries(__game.G.hp).map(([k, v]) => [k, Math.round(v)])), pg: Object.fromEntries(Object.entries(__game.G.pg).map(([k, v]) => [k, +v.toFixed(2)])) }));
const out = [];
async function shootOnce(gun, part, aim, ch, n) {
  await p.waitForFunction('__game.P.ready', null, { timeout: 60000 }); const before = await snap();
  await tapSel('#s-root button[data-m=shoot]'); await tapSel(`#r-gun button[data-id=${gun}]`); await tapSel(`#r-part button[data-id=${part}]`); await tapSel(`#r-aim button[data-id=${aim}]`); await tapSel(`#r-ch button[data-c="${ch}"]`); await tapSel('#fire');
  await p.waitForFunction('!__game.P.exec', null, { timeout: 60000 }); await p.waitForTimeout(100); const after = await snap();
  out.push({ gun, part, aim, ch, acc: await p.evaluate(([g,pt,a,c]) => +__game.accFor({gun:g,part:pt,aim:a,charge:c}).toFixed(2), [gun, part, aim, ch]), dArmor: Object.fromEntries(Object.keys(before.a).map(k => [k, before.a[k] - after.a[k]]).filter(x => x[1])), dHp: Object.fromEntries(Object.keys(before.h).map(k => [k, before.h[k] - after.h[k]]).filter(x => x[1])), pgBack: Object.fromEntries(Object.keys(before.pg).map(k => [k, +(before.pg[k] - after.pg[k]).toFixed(2)]).filter(x => x[1] > 0.001)) });
}
await shootOnce('sr', 'legFR', 'seam', 3); await shootOnce('sr', 'legFL', 'normal', 3);
for (const o of out) console.log(JSON.stringify(o));
console.log(errs); await b.close();
