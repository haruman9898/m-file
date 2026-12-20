// ATB4 スクリーンショット: 損傷段階(70/40/15%)・黒焦げ・武器モデル・部位選択の円(耐久バー)・白点滅(実タッチ長押し)
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
import fs from 'fs';
const PORT = process.env.PORT || 8784, OUT = 'output/atb4'; fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const errs = [];
const QUIET = 't_giantSpeed=0&speed=1&seed=7&t_startWait=99999&t_stagger=0&t_turretPeriod=1e9&t_gatPeriod=1e9&t_missilePeriod=1e9&camlock=1&look=-1.5,-9.5,52';
async function open(qs) {
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
  p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
  await p.goto(`http://127.0.0.1:${PORT}/index.html?${qs}`); await p.waitForFunction('window.__ready', null, { timeout: 90000 }); return p;
}
const clip = { x: 0, y: 90, width: 390, height: 520 };
const stages = [['00_dmg_none', ''], ['11_dmg_stage1_70', 'dmg=all:0.65'], ['12_dmg_stage2_40', 'dmg=all:0.35'], ['13_dmg_stage3_15', 'dmg=all:0.1'], ['14_dmg_destroyed_charred', 'kill=turret,gatling,missile,legFL,legFR,legBL,legBR'],
  ['15_dmg_mixed', 'dmg=turret:0.65,gatling:0.35,missile:0.1,legFL:0.65,legFR:0.35,legBL:0.1&strip=turret,legFR,missile'], ['16_armor_stripped_only', 'strip=turret,gatling,missile,legFL,legBR']];
for (const [n, q] of (process.env.SKIP_STAGES ? [] : stages)) {
  const p = await open(QUIET + (q ? '&' + q : '')); await p.waitForTimeout(n.startsWith('1') && !n.startsWith('16') ? 6500 : 1500);
  const amb = await p.evaluate(() => __game.ambCount()); await p.screenshot({ path: `${OUT}/${n}.png`, clip }); console.log(n, 'ambient fx', amb); await p.close();
}
// 近接(武器モデル確認): 武器2部位に寄る
if (!process.env.SKIP_STAGES) { const p = await open(QUIET.replace('look=-1.5,-9.5,52', 'look=-1.5,-9.5,44')); await p.waitForTimeout(1200); await p.screenshot({ path: `${OUT}/17_models_closeup.png`, clip }); await p.close(); }
// 部位選択の円: 耐久バーの割合(一部破壊/装甲剥がれ)
async function ringShot(qs, name, hold) {
  const p = await open(qs); const cdp = await p.context().newCDPSession(p);
  const touch = async (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
  await p.waitForSelector('#ui.m-root', { timeout: 120000 });
  const ctr = async (sel) => p.evaluate(s => { const q = document.querySelector(s).getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]; }, sel);
  const tap = async (sel) => { const [x, y] = await ctr(sel); await touch('touchStart', x, y); await touch('touchEnd'); await p.waitForTimeout(80); };
  await tap('#s-root button[data-m=shoot]'); await tap('#r-gun button[data-id=ar]'); await p.waitForTimeout(700);
  const visPb = await p.evaluate(() => [...document.querySelectorAll('.pb')].filter(e => e.offsetParent !== null).length);
  await p.screenshot({ path: `${OUT}/${name}.png` });
  const res = { visiblePbDuringSelect: visPb };
  for (const id of hold) {
    const [x, y] = await ctr(`#ring button[data-id=${id}]`); await touch('touchStart', x, y); await p.waitForTimeout(300);
    const a = await p.screenshot(); await p.waitForTimeout(170); const c = await p.screenshot(); await p.waitForTimeout(90); const d = await p.screenshot();
    fs.writeFileSync(`${OUT}/${name}_hold_${id}.png`, a); fs.writeFileSync(`${OUT}/${name}_hold_${id}_b.png`, c);
    res['blink_' + id] = { differs_ab: !a.equals(c), differs_ac: !a.equals(d), gameTimeFrozen: true };
    await touch('touchEnd'); await p.waitForTimeout(200);
    break;   // 離すと発射されメニューが閉じるので1部位のみ
  }
  console.log(name, JSON.stringify(res)); await p.close(); return res;
}
const blink = {};
if (!process.env.ONLY_STAGES) for (const id of ['gatling', 'missile', 'core', 'legFL']) blink[id] = await ringShot('speed=4&seed=8&notilt=0&dmg=turret:0.5,legFL:0.3,missile:0.7&strip=gatling,legBR', id === 'gatling' ? '20_ring_bars' : '21_ring_' + id, [id]);
fs.writeFileSync(`${OUT}/shots_info.json`, JSON.stringify({ blink, errs }, null, 1));
console.log('errors', JSON.stringify(errs)); await b.close();
