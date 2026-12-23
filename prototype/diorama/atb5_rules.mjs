// 敵の攻撃ルールの確認(狙い方・ゲージ戻し廃止・脚・ミサイル範囲・電磁ショック)。usage: PORT=8785 node atb5_rules.mjs
// 状態を直接書き込んで1項目ずつ確かめる。
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const PORT = process.env.PORT || 8785;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const errs = []; let fail = 0;
const ok = (name, cond, info) => { if (!cond) fail++; console.log(cond ? 'OK  ' : 'NG  ', name, info === undefined ? '' : JSON.stringify(info)); };
async function open(qs = '') {
  const p = await b.newPage({ viewport: { width: 390, height: 844 } });
  p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
  await p.goto(`http://127.0.0.1:${PORT}/index.html?seed=3&dprcap=0.4&t_startWait=99999&t_stagger=0&${qs}`); await p.waitForFunction('window.__ready', null, { timeout: 90000 });
  await p.evaluate(() => {
    window.put = (i, x, z) => __game.units[i].pos.set(x, 0, z);
    window.gp = () => __dbg.garm.group.position;
    window.wait = (s) => new Promise(res => { const t0 = __game.G.__t; const f = () => __game.G.__t - t0 >= s ? res() : requestAnimationFrame(f); f(); });
  });
  return p;
}
const NOW = 't_turretPeriod=1e9&t_gatPeriod=1e9&t_missilePeriod=1e9&t_giantSpeed=0&t_shockCooldown=1e9';
{ // 狙い方: 「いちばん近い機体」では合格しない配置を武器ごとに使う。[x, z, hp] を A,B,C の順に指定
  const CASES = [['turret', ['A', 'B'], [[-3, 16, 60], [-2, 16.5, 60], [-1.5, 3, 60]]],
    ['gatling', ['B'], [[-1.5, 3, 60], [-1.5, 7, 30], [10, 16, 60]]],
    ['missile', ['C'], [[-3, 6, 60], [-2, 6.5, 60], [8, 14, 60]]]];
  for (const [id, want, pos] of CASES) {
    const p = await open(NOW);
    const got = await p.evaluate(async ([id, pos]) => { pos.forEach(([x, z, hp], i) => { put(i, x, z); __game.units[i].hp = hp; }); const n = __game.log.length; __game.G.pg[id] = 1; await wait(0.3); return __game.log.slice(n).find(l => l.ev === 'target')?.unit; }, [id, pos]);
    ok(`狙い ${id} → ${want.join('/')}`, want.includes(got), got); await p.close();
  }
}
{ // ゲージは命中で戻らない
  const p = await open(NOW);
  const r = await p.evaluate(async () => { const G = __game.G; G.pg.turret = 0.5; const u = __game.units[0]; u.exec = { type: 'shoot', gun: 'sr', part: 'turret', aim: 'normal', acc: 1, t: 0, shots: 0, wait: 99999 }; const a0 = G.armor.turret; await wait(1.2); return { pg: G.pg.turret, dmg: a0 - G.armor.turret }; });
  ok('命中してもゲージは減らない', r.dmg > 0 && r.pg >= 0.5, r); await p.close();
}
{ // コア: 1回の攻撃で減る割合(%)。閉じたシャッター越しでも見て分かる量で、開いていればずっと大きい
  const r = {};
  for (const open_ of [false, true]) for (const [i, gun] of [[0, 'ar'], [1, 'sr']]) {
    const p = await open(NOW + (open_ ? '' : '&t_fbOpen=0'));
    r[`${gun} ${open_ ? '開' : '閉'}`] = await p.evaluate(async ([i, gun, op]) => { const G = __game.G; if (op) { G.shutterT = 99; await wait(1.0); } const u = __game.units[i]; u.exec = { type: 'shoot', gun, part: 'core', aim: 'normal', acc: 1, t: 0, shots: 0, wait: 99999 }; const h = G.hp.core; await wait(1.5); return +(100 * (h - G.hp.core) / G.max.core).toFixed(2); }, [i, gun, open_]);
    await p.close();
  }
  ok('コア: 閉でも1回1%以上、開は閉の2倍以上', r['ar 閉'] >= 1 && r['sr 閉'] >= 1.8 && r['ar 開'] >= 2 * r['ar 閉'] && r['sr 開'] >= 2 * r['sr 閉'], r);
}
{ // 肩ミサイル: 2発が後から着弾して脚の装甲がはがれる / 装填中は撃てない / 手持ちの銃は変わらない
  const p = await open(NOW);
  const r = await p.evaluate(async () => { const G = __game.G, u = __game.units[0]; const fire = () => { __game.P.cur = 0; __game.P.mode = 'part'; u.sel.gun = 'msl'; __game.commitShoot('legFL'); };
    const a0 = G.armor.legFL; fire(); if (u.exec) { u.exec.acc = 1; u.exec.wait = 99999; } u.ready = false; await wait(0.8); const early = a0 - G.armor.legFL; await wait(2); const reload = u.reload, gun = u.sel.gun; u.exec = null; fire(); const again = !!u.exec; __game.P.cur = -1;
    return { a0, armor: G.armor.legFL, early, reload, gun, again }; });
  ok('ミサイル: 2発着弾で脚の装甲がはがれる', r.early === 0 && r.armor === 0, r);
  ok('ミサイル: 装填中は撃てず、手持ちの銃に戻る', r.reload > 0 && !r.again && r.gun === 'ar', r);
  const m = await p.evaluate(async () => { const G = __game.G, u = __game.units[1]; const a0 = G.armor.legFR; u.exec = { type: 'shoot', gun: 'msl', part: 'legFR', aim: 'normal', acc: 0, t: 0, shots: 0, wait: 99999 }; await wait(3); return a0 - G.armor.legFR; });
  ok('ミサイル: 外れればダメージなし', m === 0, m); await p.close();
}
{ // 脚: ゲージ速度は同じ、移動速度だけ落ちる
  const p = await open('t_shockCooldown=1e9');
  const run = () => p.evaluate(async () => { const G = __game.G; put(0, 0, 20); put(1, 2, 20); put(2, -2, 20); gp().set(0, 0, -20); G.pg.turret = 0.1; G.pg.gatling = 0.1; G.pg.missile = 0.1; const t0 = G.__t, z0 = gp().z; await wait(1.0); const dt = G.__t - t0; return { rate: (G.pg.turret - 0.1) / dt, speed: (gp().z - z0) / dt }; });
  const a = await run(); await p.evaluate(() => ['legFL', 'legFR', 'legBL', 'legBR'].forEach(id => __game.killPart(id))); const c = await run();
  ok('脚4本破壊でもゲージ速度は同じ', Math.abs(c.rate / a.rate - 1) < 0.02, { before: a.rate, after: c.rate });
  ok('脚4本破壊で移動速度は1/4', Math.abs(c.speed / a.speed - 0.25) < 0.05, { before: +a.speed.toFixed(2), after: +c.speed.toFixed(2) }); await p.close();
}
{ // ミサイル: 戦場の隅の機体にも届く
  for (const [x, z] of [[37, 41], [-37, -39]]) {
    const p = await open(NOW);
    const r = await p.evaluate(async ([x, z]) => { put(0, x, z); put(1, 0, 8); put(2, 1, 8); const u = __game.units[0]; u.hp = 60; __game.G.pg.missile = 1; await wait(2.6); return u.hp; }, [x, z]);
    ok(`ミサイルが隅(${x},${z})に届く`, r < 60, r); await p.close();
  }
}
{ // 電磁ショック: 範囲外では出ない / 範囲内にとどまると予兆→放電 / 予兆中に出れば当たらない
  const p = await open('t_turretPeriod=1e9&t_gatPeriod=1e9&t_missilePeriod=1e9&t_giantSpeed=0&t_shockCooldown=1');
  const r1 = await p.evaluate(async () => { const g = gp(); put(0, g.x, g.z + 16); put(1, g.x + 16, g.z); put(2, g.x - 16, g.z); await wait(2.5); return __game.log.filter(l => l.ev === 'shock_warn').length; });
  ok('範囲外(16)では発動しない', r1 === 0, r1);
  const r2 = await p.evaluate(async () => { const g = gp(); put(0, g.x, g.z + 12); await wait(1.2); const warned = __game.teles.some(t => t.owner === 'shock'); await wait(3.8); return { warned, hp: __game.units.map(u => u.hp) }; });
  ok('範囲内(12)にとどまると発動し50ダメージ', r2.warned && r2.hp[0] === 10 && r2.hp[1] === 60, r2);
  const r3 = await p.evaluate(async () => { const g = gp(), u = __game.units[1]; put(0, g.x, g.z + 18); put(1, g.x + 12, g.z); await wait(2.4); const warned = __game.teles.some(t => t.owner === 'shock' && !t.done); put(1, g.x + 17, g.z); await wait(4); return { warned, hp: u.hp }; });
  ok('予兆中に範囲外へ出れば当たらない', r3.warned && r3.hp === 60, r3);
  await p.close();
}
console.log('NG数', fail, 'errors', JSON.stringify(errs)); await b.close();
