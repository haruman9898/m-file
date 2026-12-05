// @ts-check
// 救助ヘリ 夜の作戦画面（見下ろし2.5D・ドット絵）。pixelcore エンジンで組んだ試作。
import {
  createApp, STEP, withUrlEnv, mergeEnv, setFrame,
  bakeScene, parseGrid, layerStack, Z, OCC_CAST,
  rampFrom, buildPalette, registerPalette, hexToLinear, mixRamps,
  valueNoise, hash1, clamp,
  shapeRect, shapePoly, shapeFill, shapeEllipse, shapeOp, shapeEdge, formFlat, formPlane, formRound, formBevel, formRelief,
  patternOf, paintSurface, bakeOcclusion, keyLight,
  createParticles, createTilemap, createWind, createLife, createCamera, createCollider, defineEmitters, createLamp, createWeather,
} from './engine/pixelcore.js';

const FRAME = { width: 480, height: 270 };
const S = setFrame(FRAME.width, FRAME.height), px = S.px;

// ---- パレット：紺の単色系＋暖色アクセント1本 ----
const SNOW = rampFrom([0x050912, 0x0f1b30, 0x1d3250, 0x34527a, 0x5a7fa8, 0x8fb0cf, 0xc9dcec], 18);
const DARK = rampFrom([0x03050b, 0x0a1220, 0x142238, 0x203555], 8);       // 影になる岩・木・機体
const STEEL = rampFrom([0x0b1322, 0x1e2f4a, 0x3a5578, 0x6a8bb0, 0xa8c2dc], 8);   // ヘリと装備
const WARM = rampFrom([0x7a2c14, 0xd2561e, 0xff9a3c, 0xffd79a, 0xfff4de], 6);   // 暖色は救助の灯り・窓・フレアだけ
const LAMP = hexToLinear(0xffa04a), BEAM = hexToLinear(0xcfe4ff);
const SNOW_LIT = mixRamps([SNOW.slice(3, 15)], [0.5, 1.3].map((k) => LAMP.map((c) => c * k)), { fill: [0.12, 0.14, 0.2], steps: 8 });
const BEAM_LIT = mixRamps([SNOW.slice(3, 15)], [0.6, 1.4].map((k) => BEAM.map((c) => c * k)), { fill: [0.12, 0.14, 0.2], steps: 8 });
registerPalette('rescue', buildPalette({ ramps: [SNOW, DARK, STEEL, WARM, ...SNOW_LIT, ...BEAM_LIT] }));

const STACK = layerStack({
  planes: [{ name: 'far', z: 0.92 }], near: 1,
  haze: { color: [0.05, 0.07, 0.11], near: [0.03, 0.04, 0.07], to: 0.3 },
});

const mat = (ramp, body, kind, cell, seed, more) => ({ ramp, body, pattern: patternOf(kind, { cell, seed }), wear: 0.25, seed, ...more });

// ---- レイアウト（アップ：隊員が画面の主役。ヘリは上に大きく、小屋は左端に切れて入る）----
const W = FRAME.width, H = FRAME.height;
const HUT = { x: -Math.round(W * 0.03), y: Math.round(H * 0.42), w: px(150), h: px(62) };
const HELI = { x: Math.round(W * 0.6), y: Math.round(H * 0.15) };
const KH = 2.1;                                                           // ヘリの拡大率
const POOL = { x: Math.round(W * 0.5), y: Math.round(H * 0.74) };
const SOLD = [
  { x: POOL.x - px(78), y: POOL.y - px(4), k: 'lead' }, { x: POOL.x - px(30), y: POOL.y + px(16), k: 'medic' },
  { x: POOL.x + px(26), y: POOL.y - px(8), k: 'gun' }];
const CAS = { x: Math.round(W * 0.82), y: Math.round(H * 0.8) };
const ROLE = { lead: [STEEL[6], WARM[3]], medic: [STEEL[5], WARM[2]], gun: [STEEL[4], STEEL[7]], scout: [STEEL[3], STEEL[6]] };

function paintTree(P, x, y, h, seed) {
  for (let i = 0; i < 3; i++) {
    const r = Math.round(h * (0.36 - i * 0.07)), cy = y - Math.round(h * 0.26 * i) - r;
    const sh = shapeEllipse(x, cy, r, Math.round(r * 0.8));
    paintSurface(P, sh, formRound({ of: 'sphere', box: [x - r, cy - r * 0.8, r * 2, r * 1.6] }), mat(DARK, 4 + i, 'grain', [px(5), px(4)], seed + i, { occ: 0 }), { z: Z.PROP });
    paintSurface(P, shapeEllipse(x - Math.round(r * 0.25), cy - Math.round(r * 0.35), Math.round(r * 0.55), Math.round(r * 0.3)), formFlat(), mat(SNOW, 8, 'none', [8, 8], seed, { occ: 0 }), { z: Z.PROP - 0.01 });
  }
}

function paintFigure(P, f) {
  const [a, b] = ROLE[f.k], h = px(46), w = px(17), x = f.x, y = f.y, R = Math.round;
  const sh = (cx, cy, rx, ry, fm, m, z) => paintSurface(P, shapeEllipse(cx, cy, rx, ry), fm, m, { z });
  paintSurface(P, shapeEllipse(x + px(3), y + 1, w * 0.95, px(4)), formFlat(), mat(DARK, 0, 'none', [8, 8], 1, { occ: 0 }), { z: Z.WALL + 0.02, ztest: false });   // 足元の影
  for (const dx of [-0.2, 0.2]) {                                                                                         // 脚2本
    const lg = [x + dx * w - px(3), y - h * 0.34, px(6), h * 0.34];
    paintSurface(P, shapeRect(...lg), formRound({ of: 'cylinder', box: lg }), mat(DARK, 2, 'none', [8, 8], 2, { occ: 0 }), { z: Z.ACTOR });
  }
  const pk = [x - w * 0.78, y - h * 0.74, px(7), h * 0.36];                                                                // 背負い装備（役割色）
  paintSurface(P, shapeRect(...pk), formBevel(shapeRect(...pk), { width: 1 }), mat(STEEL, 2, 'none', [8, 8], 7, { occ: 0 }), { z: Z.ACTOR });
  P.brush({ z: Z.ACTOR - 0.02, occ: 0, emis: 0 }); P.rect(R(pk[0]), R(pk[1] + 2), px(7), px(4), a);
  const tr = [x - w * 0.5, y - h * 0.78, w, h * 0.5];                                                                      // 胴
  paintSurface(P, shapeRect(...tr), formRound({ of: 'cylinder', box: tr }), mat(DARK, 4, 'none', [8, 8], 3, { occ: 0 }), { z: Z.ACTOR - 0.01 });
  P.brush({ z: Z.ACTOR - 0.03, occ: 0, emis: 0 }); P.rect(R(tr[0]), R(tr[1]), R(w), 2, STEEL[4]);                           // 肩の縁（光を受ける）
  const hd = [x - w * 0.36, y - h, w * 0.72, h * 0.24];                                                                    // 頭とヘルメット
  sh(x, hd[1] + hd[3] * 0.55, hd[2] / 2, hd[3] / 2, formRound({ of: 'sphere', box: hd }), mat(STEEL, 6, 'none', [8, 8], 4, { occ: 0 }), Z.ACTOR - 0.03);
  P.brush({ z: Z.ACTOR - 0.05, occ: 0, emis: 0 }); P.rect(R(hd[0]), R(hd[1] + hd[3] * 0.35), R(hd[2]), 3, b);
  P.rect(R(x + w * 0.2), R(y - h * 0.62), px(13), 2, DARK[3]); P.rect(R(x + w * 0.2), R(y - h * 0.62) - 1, px(5), 1, STEEL[3]);   // 銃
}

function bake(seed) {
  return bakeScene({
    seed, view: [W, H], grid: parseGrid(Array.from({ length: Math.ceil(H / 8) }, () => '.'.repeat(Math.ceil((W * 1.5) / 8)))),
    layers: STACK.layers,
    stages: [
      { name: 'far', paint(ctx) { const F = ctx.layers.far; paintSurface(F, shapeRect(0, 0, F.w, F.h), formFlat(), mat(SNOW, 2, 'grain', [px(40), px(30)], seed, { detail: STACK.planes[0].detail }), {}); } },
      {
        name: 'surface', paint(ctx) {
          const P = ctx.layers.surface;
          // 地面：雪原。うねる起伏（ドリフト）＋ふぶきの筋。光を受ける正面向きの面（occ 0）
          const g = shapeRect(0, 0, P.w, P.h);
          paintSurface(P, g, formRelief({ shape: g, round: px(30), bumps: [[0.008 / S.k, S.len(5)]], seed }),
            mat(SNOW, 5, 'none', [px(16), px(11)], seed + 1, { occ: 0, wear: 0.05 }), { z: Z.WALL });
          // 踏み跡：POOL から小屋へ続く暗い帯
          for (let i = 0; i < 26; i++) {
            const t = i / 25, tx = POOL.x - px(60) - t * (POOL.x - px(60) - (HUT.x + HUT.w * 0.55)), ty = POOL.y - px(10) - t * (POOL.y - px(10) - (HUT.y + HUT.h + px(10))) + Math.sin(t * 6) * px(3);
            paintSurface(P, shapeEllipse(tx, ty + (i % 2) * 2, 2, 1), formFlat(), mat(SNOW, 2, 'none', [8, 8], seed, { occ: 0 }), { z: Z.WALL + 0.01, ztest: false });
          }
          // 小屋：前面（窓あり）・屋根（上面 2面）・影を落とす本体
          const { x, y, w, h } = HUT, ex = px(20), ey = px(30);
          const front = shapeOp(shapeRect(x, y, w, h), shapeRect(x + px(62), y + px(22), px(14), px(40)), 'sub');
          paintSurface(P, front, formBevel(shapeRect(x, y, w, h), { width: 1 }), mat(DARK, 3, 'boards', [px(40), px(5)], seed + 3, { occ: OCC_CAST }), { z: Z.PROP });
          paintSurface(P, shapePoly([x - px(4), y, x + w + px(4), y, x + w + ex, y - ey, x - px(4) + ex, y - ey]),
            formPlane({ origin: [x, y], axes: [1, 0, -ex / w, ey / w], normal: [0, -0.9] }), mat(SNOW, 8, 'grain', [px(30), px(10)], seed + 4, { occ: OCC_CAST }), { z: Z.PROP - 0.01 });
          paintSurface(P, shapePoly([x + w + px(4), y, x + w + ex, y - ey, x + w + ex, y + h - ey, x + w + px(4), y + h]),
            formPlane({ origin: [x + w, y], axes: [ex / w, -ey / w, 0, 1], normal: [0.8, 0] }), mat(DARK, 2, 'boards', [px(30), px(5)], seed + 5, { occ: OCC_CAST }), { z: Z.PROP });
          // 窓と戸口の灯り（発光）
          P.brush({ z: Z.PROP - 0.02, occ: 0, emis: 235 });
          for (const wx of [x + px(18), x + px(104)]) P.rect(wx, y + px(18), px(22), px(16), WARM[3]);
          P.rect(x + px(63), y + px(36), px(12), px(24), WARM[2]);
          P.brush({ z: Z.PROP, occ: 0, emis: 0 });
          // 木・岩
          for (const [tx, ty, th] of [[W * 0.16, H - px(10), px(80)], [W * 0.31, H - px(2), px(64)], [W - px(34), px(60), px(84)], [W * 0.36, px(34), px(52)]]) paintTree(P, Math.round(tx), Math.round(ty), th, seed + Math.round(tx));
          for (const [rx, ry, rr] of [[W * 0.7, H * 0.93, 13], [W * 0.92, H * 0.58, 9], [W * 0.33, H * 0.6, 8]]) {
            const bx = [rx - px(rr), ry - px(rr) * 0.7, px(rr) * 2, px(rr) * 1.4];
            paintSurface(P, shapeEdge(shapeEllipse(rx, ry, px(rr), px(rr) * 0.7), { kind: 'chip', sides: 'top', seed }), formRound({ of: 'dome', box: bx }), mat(DARK, 2, 'grain', [px(6), px(5)], seed, { occ: OCC_CAST }), { z: Z.PROP });
          }
          // 要救助者：雪の上に横たわる姿
          paintSurface(P, shapeEllipse(CAS.x, CAS.y + 2, px(20), px(6)), formFlat(), mat(DARK, 0, 'none', [8, 8], 1, { occ: 0 }), { z: Z.WALL + 0.02, ztest: false });
          const cb = [CAS.x - px(18), CAS.y - px(8), px(34), px(12)];
          paintSurface(P, shapeRect(...cb), formRound({ of: 'cylinderX', box: cb }), mat(STEEL, 2, 'none', [8, 8], 5, { occ: 0 }), { z: Z.ACTOR });
          paintSurface(P, shapeEllipse(CAS.x + px(20), CAS.y - px(2), px(7), px(7)), formRound({ of: 'sphere', box: [CAS.x + px(13), CAS.y - px(9), px(14), px(14)] }), mat(STEEL, 3, 'none', [8, 8], 6, { occ: 0 }), { z: Z.ACTOR });
          // ヘリ：上空なので地面の上に高さ(z)を持たせ、胴体・テール・ローターの残像
          const hx = HELI.x, hy = HELI.y;
          { const ro = shapeEllipse(hx, hy - px(KH * 10), px(KH * 56), px(KH * 16)); paintSurface(P, shapeOp(ro, shapeEllipse(hx, hy - px(KH * 10), px(KH * 54), px(KH * 14.5)), 'sub'), formFlat(), mat(STEEL, 3, 'none', [8, 8], 10, { occ: 0 }), { z: Z.HERO - 0.01 }); }
          const hb = [hx - px(KH * 26), hy - px(KH * 9), px(KH * 52), px(KH * 18)];
          paintSurface(P, shapeEllipse(hx + px(KH * 14), hy + px(KH * 66), px(KH * 34), px(KH * 9)), formFlat(), mat(SNOW, 3, 'none', [8, 8], 1, { occ: 0 }), { z: Z.WALL + 0.02, ztest: false });
          paintSurface(P, shapePoly([hx + px(KH * 20), hy - px(KH * 3), hx + px(KH * 66), hy - px(KH * 2), hx + px(KH * 66), hy + px(KH * 2), hx + px(KH * 20), hy + px(KH * 5)]),
            formRound({ of: 'cylinderX', box: [hx + px(KH * 20), hy - px(KH * 3), px(KH * 46), px(KH * 8)] }), mat(STEEL, 3, 'none', [8, 8], 7, { occ: 0 }), { z: Z.HERO - 0.02 });
          paintSurface(P, shapeEllipse(hx, hy, px(KH * 26), px(KH * 9)), formRound({ of: 'cylinderX', box: hb }), mat(STEEL, 4, 'courses', [px(KH * 14), px(KH * 6)], seed + 8, { occ: 0 }), { z: Z.HERO - 0.02 });
          paintSurface(P, shapeEllipse(hx - px(KH * 12), hy - px(KH * 2), px(KH * 9), px(KH * 5)), formRound({ of: 'dome', box: [hx - px(KH * 21), hy - px(KH * 7), px(KH * 18), px(KH * 10)] }), mat(STEEL, 6, 'none', [8, 8], 9, { occ: 0 }), { z: Z.HERO - 0.04 });
          P.brush({ z: Z.HERO - 0.05, occ: 0, emis: 0 }); P.rect(hx - px(KH * 26), hy + 1, px(KH * 52), 2, WARM[1]);   // 機体の救助色の帯
          paintSurface(P, shapeRect(hx - 1, hy - px(KH * 14), 2, px(KH * 6)), formFlat(), mat(STEEL, 5, 'none', [8, 8], 11, { occ: 0 }), { z: Z.HERO - 0.06 });
          P.brush({ z: Z.PROP, occ: 0, emis: 255 });                      // 機体の灯と要救助者のフレア芯
          P.rect(hx - px(KH * 26), hy + px(KH * 2), 3, 2, WARM[4]); P.rect(CAS.x + px(KH * 14), CAS.y - px(KH * 2), 3, 3, WARM[4]);
          P.brush({ z: Z.SURFACE, occ: 255, emis: 0 });
          bakeOcclusion(P);
        },
      },
      {
        name: 'fore', paint(ctx) {
          const N = ctx.layers.fore, ink = DARK[0];
          const blob = (cx, cy, rx, ry) => shapeFill(N, shapeEdge(shapeEllipse(cx, cy, rx, ry), { kind: 'step', sides: 'top', amp: px(5), cell: px(7), seed }), ink);
          blob(-px(6), H * 0.18, px(70), px(60)); blob(px(40), -px(8), px(60), px(30)); blob(W + px(6), H * 0.12, px(66), px(70)); blob(W - px(50), -px(6), px(60), px(34));
          blob(-px(8), H * 0.97, px(80), px(40)); blob(W * 0.62, H + px(14), px(110), px(30)); blob(W + px(4), H * 0.94, px(60), px(42));
        },
      },
    ],
  });
}

const KEY = keyLight({ azimuth: 135, elevation: 38 });                   // 月明かり：左上から。影は右下へ
const ENV = withUrlEnv(STACK.apply(mergeEnv({
  palette: 'rescue',
  sky: { top: [0.015, 0.02, 0.04], bottom: [0.03, 0.04, 0.08] },
  ambient: { near: [0.1, 0.13, 0.2], far: [0.12, 0.15, 0.22] },
  sun: { color: [0.5, 0.65, 1.0], intensity: 1.1, cast: { floor: 0.3, floorFar: 0.5 }, farWell: 0 },
  gi: { sky: [0.05, 0.07, 0.12], skyBelow: 0.1, emissiveGain: 2 },
  rim: { plane: true, width: 1, color: [0.5, 0.64, 0.95], gain: 0.9 },
  areas: [],
  shafts: { mode: 'parallel', dir: [0.12, 1], color: [0.7, 0.8, 1.0], intensity: 0, levels: 2 },
  bloom: { threshold: 0.85, intensity: 1.5, radius: S.len(8), halo: 0.12, quant: 0.05, glow: { gain: 1.3, radius: S.len(7), window: S.len(9) } },
  lights: { wobble: 0.15, dither: 0.02 },
  grade: { dither: 0.04, ditherFar: 0 },
  frame: [0.01, 0.014, 0.025], toe: [0.015, 0.02, 0.03, 5], actorLight: [0.12, 0.15, 0.22],
  litClamp: 0.7, emissiveGain: 0.5,
}, KEY)));

function drawSoldier(r, f, t) {
  const [a, b] = ROLE[f.k], h = px(46), w = px(17), R = Math.round;
  const sp = f.k === 'medic' ? 16 : f.k === 'lead' ? 13 : 10, ph = t * 6 + f.x * 0.37;
  const wrap = (v) => ((v % 1) + 1) % 1;
  const x = R(f.x + ((t * sp) % px(60))), y = f.y, bob = Math.abs(Math.sin(ph)) > 0.6 ? -1 : 0;
  const sw = Math.sin(ph) * px(5);
  const B = r.batch;
  B.style({ z: Z.WALL - 0.01, occ: 0, emis: 0 }); B.ellipse(x + px(3), y + 1, R(w * 0.95), px(4), 0, DARK[0]);
  B.style({ z: Z.ACTOR, occ: 0 });
  B.capsule(x - px(3), y - R(h * 0.34) + bob, R(x - px(3) + sw), y - 1, 3, 3, DARK[2]);
  B.capsule(x + px(3), y - R(h * 0.34) + bob, R(x + px(3) - sw), y - 1, 3, 3, DARK[2]);
  B.style({ z: Z.ACTOR - 0.01 });
  B.rect(R(x - w * 0.78), R(y - h * 0.74) + bob, px(7), R(h * 0.36), STEEL[2]);
  B.rect(R(x - w * 0.5), R(y - h * 0.78) + bob, R(w), R(h * 0.5), DARK[3]);
  B.style({ z: Z.ACTOR - 0.03 });
  B.rect(R(x - w * 0.78) , R(y - h * 0.74) + bob + 2, px(7), px(4), a);
  B.rect(R(x - w * 0.5), R(y - h * 0.78) + bob, R(w), 2, STEEL[4]);
  B.circle(x, R(y - h * 0.88) + bob, R(w * 0.36), STEEL[6]);
  B.style({ z: Z.ACTOR - 0.05 });
  B.rect(R(x - w * 0.36), R(y - h * 0.94) + bob, R(w * 0.72), 3, b);
  B.rect(R(x + w * 0.2), R(y - h * 0.62) + bob, px(13), 2, DARK[3]);
}

let T = 0;
function scene(app) {
  const baked = bake(app.seed);
  const wind = createWind({ x: S.len(8), gust: S.len(10), seed: 1 });
  const ps = createParticles({ capacity: 600, seed: 1 });
  const emit = defineEmitters(ps, { dust: { colors: [SNOW[10], SNOW[8]] } });
  const col = createCollider({ tilemap: createTilemap(parseGrid(['.']), { walls: false }), rects: [] });
  const life = createLife({ wind, particles: ps, events: app.events, collider: col, emit, view: [W, H], seed: 1 });
  life.add(createLamp({ x: POOL.x, y: POOL.y - px(4), color: BEAM, intensity: 2.0, radius: px(90), model: 'steady', name: 'search' }));
  life.add(createWeather(ps, { kind: 'snow', view: [W, H], colors: [SNOW[14], SNOW[11]], seed: 1 }));
  const cam = createCamera({ viewW: W, viewH: H, seed: 1 }); cam.setScene({ pxW: W, pxH: H }); cam.snap({ x: W / 2 - 4, y: H / 2, w: 8, h: 8, vx: 0, onGround: true });
  return {
    camera: cam,
    enter() { app.renderer?.setEnvironment(Object.assign(ENV, { well: { x: 0, parallax: STACK.depth.PARALLAX.FAR } })); app.renderer?.preloadPalette('rescue'); app.setLayers(baked); },
    update(dt) { T += dt; life.update(dt, cam); ps.update(dt, col, wind.sample); },
    time(t) { T = t; for (let i = 0, n = Math.round(t / STEP); i < n; i++) { life.update(STEP, cam); ps.update(STEP, col, wind.sample); } },
    render(r) {
      ps.drawInto(r.batch, r.fx, null);
      // 隊員：歩行（1/60の固定時計の整数pxで動く）。足を交互に振り、1pxだけ上下する
      for (const f of SOLD) drawSoldier(r, f, T);
      r.fx.style({ blend: 'add' });
      const breath = 0.9 + 0.1 * Math.sin(T * 2.1);
      const x0 = HELI.x - px(KH * 18), y0 = HELI.y + px(KH * 8), x1 = POOL.x, y1 = POOL.y;
      r.fx.poly([x0 - 2, y0, x0 + 2, y0, x1 + px(34), y1 + px(8), x1 - px(34), y1 + px(8)], 0xcfe4ff, 0.10 * breath, 4);
      r.fx.poly([x0 - 1, y0, x0 + 1, y0, x1 + px(18), y1 + px(4), x1 - px(18), y1 + px(4)], 0xe6f0ff, 0.10 * breath, 4);
      // フレアのゆらぎ（暖色の光だまり）
      const fl = 0.75 + 0.25 * Math.sin(T * 17) * Math.sin(T * 7.3 + 1) + 0.1 * Math.sin(T * 41);
      r.fx.glow(CAS.x - px(34), CAS.y - px(3), px(46), 0xff9a3c, 0.35 * fl, 2);
      r.fx.glow(CAS.x - px(34), CAS.y - px(3), px(14), 0xffd79a, 0.5 * fl, 2);
      // ローター：回転するブレード（ヘリの高さの円盤上。4枚の残像を段階的に）
      r.fx.style({ blend: 'alpha' });
      const rcx = HELI.x, rcy = HELI.y - px(KH * 10), RR = px(KH * 55), step = Math.floor(T * 24) / 24, th0 = step * 9;
      for (let b = 0; b < 4; b++) {
        const th = th0 + b * Math.PI / 2, ex = rcx + Math.cos(th) * RR, ey = rcy + Math.sin(th) * RR * 0.29;
        r.fx.line(rcx, rcy, Math.round(ex), Math.round(ey), 2, 0x8fb0cf, b === 0 ? 0.55 : 0.3);
      }
      r.fx.circle(rcx, rcy, 3, 0x1d3250, 0.9);
      life.drawFx(r.fx); life.lights(r); life.areas(ENV);
    },
    drawUi() {},
  };
}
const canvas = document.getElementById('view');
const app = await createApp({ canvas, ...FRAME, seed: 1, scenes: { main: scene }, initial: 'main', input: { preset: 'topdown' }, rendererOptions: { depth: STACK.depth }, audio: { manifest: {}, storageKey: 'rescue.audio' } });
app.start();
