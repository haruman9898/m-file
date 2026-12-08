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

// ---- レイアウト（全部 画面比。見下ろし斜め：地面は正面向きの面、立つ物は前面＋上面）----
const W = FRAME.width, H = FRAME.height;
const HUT = { x: Math.round(W * 0.09), y: Math.round(H * 0.38), w: px(96), h: px(40) };
const HELI = { x: Math.round(W * 0.66), y: Math.round(H * 0.2) };
const POOL = { x: HELI.x - px(8), y: Math.round(H * 0.74) };            // 捜索灯の落ちる場所
const SOLD = [                                                           // x, y, 役割
  { x: POOL.x - px(40), y: POOL.y - px(6), k: 'lead' }, { x: POOL.x - px(14), y: POOL.y + px(10), k: 'medic' },
  { x: POOL.x + px(22), y: POOL.y - px(10), k: 'gun' }, { x: POOL.x + px(52), y: POOL.y + px(6), k: 'scout' }];
const CAS = { x: Math.round(W * 0.9), y: Math.round(H * 0.8) };         // 要救助者とフレア
const ROLE = { lead: [STEEL[6], WARM[3]], medic: [STEEL[5], WARM[2]], gun: [STEEL[4], STEEL[7]], scout: [STEEL[3], STEEL[6]] };

function paintTree(P, x, y, h, seed) {                                  // 針葉樹：見下ろしで丸い影の塊＋雪
  for (let i = 0; i < 3; i++) {
    const r = Math.round(h * (0.34 - i * 0.07)), cy = y - Math.round(h * 0.28 * i) - r;
    const sh = shapeEllipse(x, cy, r, Math.round(r * 0.8));
    paintSurface(P, sh, formRound({ of: 'sphere', box: [x - r, cy - r * 0.8, r * 2, r * 1.6] }), mat(DARK, 4 + i, 'grain', [px(5), px(4)], seed + i, { occ: 0 }), { z: Z.PROP });
  }
}

function paintFigure(P, f) {
  const [a, b] = ROLE[f.k], h = px(24), w = px(9), x = f.x, y = f.y;
  const body = [x - w / 2, y - h * 0.75, w, h * 0.8], head = [x - w * 0.4, y - h, w * 0.8, h * 0.28];
  paintSurface(P, shapeEllipse(x, y + 1, w * 0.9, px(2.5)), formFlat(), mat(DARK, 0, 'none', [8, 8], 1, { occ: 0 }), { z: Z.WALL + 0.02, ztest: false });   // 足元の影
  paintSurface(P, shapeRect(...body), formRound({ of: 'cylinder', box: body }), mat(DARK, 3, 'none', [8, 8], 2, { occ: 0 }), { z: Z.ACTOR });
  paintSurface(P, shapeRect(body[0], body[1] + px(2), w, px(2)), formFlat(), mat(STEEL, 5, 'none', [8, 8], 3, { occ: 0 }), { z: Z.ACTOR - 0.01 });
  paintSurface(P, shapeEllipse(x, head[1] + head[3] / 2, head[2] / 2, head[3] / 2), formRound({ of: 'sphere', box: head }), mat(STEEL, 6, 'none', [8, 8], 4, { occ: 0 }), { z: Z.ACTOR - 0.01 });
  P.brush({ z: Z.ACTOR - 0.03, occ: 0, emis: 0 });                        // 役割の色：ヘルメットの帯と背中の装備（暖色は隊長と衛生兵だけ）
  P.rect(Math.round(head[0]), Math.round(head[1] + 1), Math.round(head[2]), 2, b);
  P.rect(Math.round(x - w / 2 - 2), Math.round(y - h * 0.6), 3, px(8), a);
  P.rect(Math.round(x + w * 0.2), Math.round(y - h * 0.5), px(5), 1, DARK[3]);   // 銃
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
          const { x, y, w, h } = HUT, ex = px(14), ey = px(22);
          const front = shapeOp(shapeRect(x, y, w, h), shapeRect(x + px(38), y + px(14), px(10), px(26)), 'sub');
          paintSurface(P, front, formBevel(shapeRect(x, y, w, h), { width: 1 }), mat(DARK, 3, 'boards', [px(40), px(5)], seed + 3, { occ: OCC_CAST }), { z: Z.PROP });
          paintSurface(P, shapePoly([x - px(4), y, x + w + px(4), y, x + w + ex, y - ey, x - px(4) + ex, y - ey]),
            formPlane({ origin: [x, y], axes: [1, 0, -ex / w, ey / w], normal: [0, -0.9] }), mat(SNOW, 8, 'grain', [px(30), px(10)], seed + 4, { occ: OCC_CAST }), { z: Z.PROP - 0.01 });
          paintSurface(P, shapePoly([x + w + px(4), y, x + w + ex, y - ey, x + w + ex, y + h - ey, x + w + px(4), y + h]),
            formPlane({ origin: [x + w, y], axes: [ex / w, -ey / w, 0, 1], normal: [0.8, 0] }), mat(DARK, 2, 'boards', [px(30), px(5)], seed + 5, { occ: OCC_CAST }), { z: Z.PROP });
          // 窓と戸口の灯り（発光）
          P.brush({ z: Z.PROP - 0.02, occ: 0, emis: 235 });
          for (const wx of [x + px(12), x + px(66)]) P.rect(wx, y + px(12), px(14), px(10), WARM[3]);
          P.rect(x + px(39), y + px(24), px(8), px(14), WARM[2]);
          P.brush({ z: Z.PROP, occ: 0, emis: 0 });
          // 木・岩
          for (const [tx, ty, th] of [[px(18), H - px(30), px(60)], [px(48), H - px(12), px(48)], [W - px(20), px(40), px(64)], [W - px(60), px(24), px(46)], [W * 0.46, px(26), px(42)], [W * 0.33, H - px(14), px(40)]]) paintTree(P, Math.round(tx), Math.round(ty), th, seed + Math.round(tx));
          for (const [rx, ry, rr] of [[W * 0.5, H * 0.92, 9], [W * 0.78, H * 0.56, 7], [W * 0.27, H * 0.7, 6]]) {
            const bx = [rx - px(rr), ry - px(rr) * 0.7, px(rr) * 2, px(rr) * 1.4];
            paintSurface(P, shapeEdge(shapeEllipse(rx, ry, px(rr), px(rr) * 0.7), { kind: 'chip', sides: 'top', seed }), formRound({ of: 'dome', box: bx }), mat(DARK, 2, 'grain', [px(6), px(5)], seed, { occ: OCC_CAST }), { z: Z.PROP });
          }
          // 要救助者：雪の上に横たわる姿
          paintSurface(P, shapeEllipse(CAS.x, CAS.y + 2, px(9), px(3)), formFlat(), mat(DARK, 0, 'none', [8, 8], 1, { occ: 0 }), { z: Z.WALL + 0.02, ztest: false });
          const cb = [CAS.x - px(8), CAS.y - px(4), px(16), px(6)];
          paintSurface(P, shapeRect(...cb), formRound({ of: 'cylinderX', box: cb }), mat(STEEL, 2, 'none', [8, 8], 5, { occ: 0 }), { z: Z.ACTOR });
          paintSurface(P, shapeEllipse(CAS.x + px(9), CAS.y - px(1), px(3), px(3)), formRound({ of: 'sphere', box: [CAS.x + px(6), CAS.y - px(4), px(6), px(6)] }), mat(STEEL, 3, 'none', [8, 8], 6, { occ: 0 }), { z: Z.ACTOR });
          // ヘリ：上空なので地面の上に高さ(z)を持たせ、胴体・テール・ローターの残像
          const hx = HELI.x, hy = HELI.y;
          { const ro = shapeEllipse(hx, hy - px(1.35 * 10), px(1.35 * 56), px(1.35 * 16)); paintSurface(P, shapeOp(ro, shapeEllipse(hx, hy - px(1.35 * 10), px(1.35 * 54), px(1.35 * 14.5)), 'sub'), formFlat(), mat(STEEL, 3, 'none', [8, 8], 10, { occ: 0 }), { z: Z.HERO - 0.01 }); }
          const hb = [hx - px(1.35 * 26), hy - px(1.35 * 9), px(1.35 * 52), px(1.35 * 18)];
          paintSurface(P, shapeEllipse(hx + px(1.35 * 14), hy + px(1.35 * 66), px(1.35 * 34), px(1.35 * 9)), formFlat(), mat(SNOW, 1, 'none', [8, 8], 1, { occ: 0 }), { z: Z.WALL + 0.02, ztest: false });  // 地面に落ちる機影
          paintSurface(P, shapePoly([hx + px(1.35 * 20), hy - px(1.35 * 3), hx + px(1.35 * 66), hy - px(1.35 * 2), hx + px(1.35 * 66), hy + px(1.35 * 2), hx + px(1.35 * 20), hy + px(1.35 * 5)]),
            formRound({ of: 'cylinderX', box: [hx + px(1.35 * 20), hy - px(1.35 * 3), px(1.35 * 46), px(1.35 * 8)] }), mat(STEEL, 3, 'none', [8, 8], 7, { occ: 0 }), { z: Z.HERO - 0.02 });
          paintSurface(P, shapeEllipse(hx, hy, px(1.35 * 26), px(1.35 * 9)), formRound({ of: 'cylinderX', box: hb }), mat(STEEL, 4, 'courses', [px(1.35 * 14), px(1.35 * 6)], seed + 8, { occ: 0 }), { z: Z.HERO - 0.02 });
          paintSurface(P, shapeEllipse(hx - px(1.35 * 12), hy - px(1.35 * 2), px(1.35 * 9), px(1.35 * 5)), formRound({ of: 'dome', box: [hx - px(1.35 * 21), hy - px(1.35 * 7), px(1.35 * 18), px(1.35 * 10)] }), mat(STEEL, 6, 'none', [8, 8], 9, { occ: 0 }), { z: Z.HERO - 0.04 });
          P.brush({ z: Z.HERO - 0.05, occ: 0, emis: 0 }); P.rect(hx - px(1.35 * 26), hy + 1, px(1.35 * 52), 2, WARM[1]);   // 機体の救助色の帯
          paintSurface(P, shapeRect(hx - 1, hy - px(1.35 * 14), 2, px(1.35 * 6)), formFlat(), mat(STEEL, 5, 'none', [8, 8], 11, { occ: 0 }), { z: Z.HERO - 0.06 });
          for (const f of SOLD) paintFigure(P, f);
          P.brush({ z: Z.PROP, occ: 0, emis: 255 });                      // 機体の灯と要救助者のフレア芯
          P.rect(hx - px(1.35 * 26), hy + px(1.35 * 2), 3, 2, WARM[4]); P.rect(CAS.x + px(1.35 * 14), CAS.y - px(1.35 * 2), 3, 3, WARM[4]);
          P.brush({ z: Z.SURFACE, occ: 255, emis: 0 });
          bakeOcclusion(P);
        },
      },
      {
        name: 'fore', paint(ctx) {
          const N = ctx.layers.fore, ink = DARK[0];
          const blob = (cx, cy, rx, ry) => shapeFill(N, shapeEdge(shapeEllipse(cx, cy, rx, ry), { kind: 'step', sides: 'top', amp: px(5), cell: px(7), seed }), ink);
          blob(-px(6), N.h * 0.18, px(70), px(60)); blob(px(40), -px(8), px(60), px(30)); blob(N.w + px(6), N.h * 0.12, px(66), px(70)); blob(N.w - px(50), -px(6), px(60), px(34));
          blob(-px(8), N.h * 0.97, px(80), px(40)); blob(N.w * 0.62, N.h + px(14), px(110), px(30)); blob(N.w + px(4), N.h * 0.94, px(60), px(42));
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
    update(dt) { life.update(dt, cam); ps.update(dt, col, wind.sample); },
    time(t) { for (let i = 0, n = Math.round(t / STEP); i < n; i++) { life.update(STEP, cam); ps.update(STEP, col, wind.sample); } },
    render(r) {
      ps.drawInto(r.batch, r.fx, null);
      // 捜索灯の光芒：機体から地面へ、加算の淡い円錐（段階は2段）
      r.fx.style({ blend: 'add' });
      const x0 = HELI.x - px(18), y0 = HELI.y + px(8), x1 = POOL.x, y1 = POOL.y;
      r.fx.poly([x0 - 2, y0, x0 + 2, y0, x1 + px(34), y1 + px(8), x1 - px(34), y1 + px(8)], 0xcfe4ff, 0.10, 4);
      r.fx.poly([x0 - 1, y0, x0 + 1, y0, x1 + px(18), y1 + px(4), x1 - px(18), y1 + px(4)], 0xe6f0ff, 0.10, 4);
      life.drawFx(r.fx); life.lights(r); life.areas(ENV);
    },
    drawUi() {},
  };
}
const canvas = document.getElementById('view');
const app = await createApp({ canvas, ...FRAME, seed: 1, scenes: { main: scene }, initial: 'main', input: { preset: 'topdown' }, rendererOptions: { depth: STACK.depth }, audio: { manifest: {}, storageKey: 'rescue.audio' } });
app.start();
