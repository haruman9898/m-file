import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto('http://localhost:8768/index.html?speed=3');
await p.waitForSelector('#ui.m-root', { timeout: 120000 });
await p.click('#s-root button[data-m=shoot]'); await p.waitForTimeout(300);
await p.click('#r-gun button >> nth=0'); await p.waitForTimeout(600);
await p.screenshot({ path: 'output/atb3c/01_ring.png' });
for (const [id, n] of [['legFL', '02_blink_legFL'], ['turret', '03_blink_turret'], ['core', '04_blink_core']]) {
  const bb = await p.locator(`#ring button[data-id=${id}]`).boundingBox(); await p.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2); await p.waitForTimeout(150);
  await p.screenshot({ path: `output/atb3c/${n}.png` });
}
console.log(JSON.stringify(errs)); await b.close();
