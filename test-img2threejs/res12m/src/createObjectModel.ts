import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { BokehPass } from 'three/examples/jsm/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

export type ProceduralModelOptions = {
  wireframe?: boolean;
  castShadow?: boolean;
  receiveShadow?: boolean;
  textureSize?: number;
  textureAnisotropy?: number;
  qualityPriority?: 'reference-fidelity' | 'balanced';
};

export type ProceduralModelRuntime = {
  nodes: Record<string, THREE.Object3D>;
  meshes: Record<string, THREE.Mesh>;
  sockets: Record<string, THREE.Object3D>;
  colliders: Record<string, unknown>;
  destructionGroups: Record<string, THREE.Object3D[]>;
};

type SculptMaterialSpec = Record<string, any>;

type TaperedStation = { position: [number, number, number]; rx: number; rz: number; twist?: number };

// Frames come from PARALLEL TRANSPORT, not from a Frenet frame. A Frenet frame is defined by
// the curve's normal, which flips sign wherever the path has an inflection or straightens out,
// and every flip twists the surface 180 degrees within one segment. Carrying the previous frame
// forward and removing only its along-path component keeps the twist continuous. THREE's own
// extrudePath and TubeGeometry do not expose this, which is why this is hand-built.
function buildTaperedSweepGeometry(
  sweep: { stations: TaperedStation[]; radialSegments?: number; capEnds?: boolean },
): THREE.BufferGeometry {
  const stations = sweep.stations;
  if (stations.length < 2) throw new Error('tapered-sweep needs at least two stations');
  const radial = Math.max(3, sweep.radialSegments ?? 10);
  const centres = stations.map((s) => new THREE.Vector3(...s.position));

  const tangents = centres.map((_, i) => {
    const prev = centres[Math.max(0, i - 1)];
    const next = centres[Math.min(centres.length - 1, i + 1)];
    const t = next.clone().sub(prev);
    // Coincident neighbours would normalise to NaN and poison every downstream vertex.
    return t.lengthSq() < 1e-12 ? new THREE.Vector3(0, 1, 0) : t.normalize();
  });

  // Seed a reference axis that is not parallel to the first tangent, or the first cross
  // product is degenerate and the whole sweep collapses to a line.
  let ref = new THREE.Vector3(0, 0, 1);
  if (Math.abs(tangents[0].dot(ref)) > 0.9) ref = new THREE.Vector3(1, 0, 0);

  const normals: THREE.Vector3[] = [];
  const binormals: THREE.Vector3[] = [];
  let carried = ref.clone().sub(tangents[0].clone().multiplyScalar(ref.dot(tangents[0]))).normalize();
  for (let i = 0; i < tangents.length; i += 1) {
    const t = tangents[i];
    // Project the carried frame back onto the plane perpendicular to this tangent.
    const n = carried.clone().sub(t.clone().multiplyScalar(carried.dot(t)));
    if (n.lengthSq() < 1e-12) {
      const fallback = Math.abs(t.y) > 0.9 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 1, 0);
      n.copy(fallback.sub(t.clone().multiplyScalar(fallback.dot(t))));
    }
    n.normalize();
    normals.push(n);
    binormals.push(new THREE.Vector3().crossVectors(t, n).normalize());
    carried = n;
  }

  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  const ringStart: number[] = [];
  const isPoint: boolean[] = [];

  for (let i = 0; i < stations.length; i += 1) {
    const st = stations[i];
    const v = i / (stations.length - 1);
    ringStart.push(positions.length / 3);
    // A station whose section has collapsed emits ONE vertex, not a ring of radius zero.
    // A degenerate ring still carries `radial` coincident vertices and `radial` zero-area
    // triangles, so the lock ends in a blunt cap the width of the floating-point noise
    // rather than at a point -- and a hair lock, a horn or a blade tip has to reach a point.
    if (st.rx <= 1e-6 && st.rz <= 1e-6) {
      isPoint.push(true);
      positions.push(centres[i].x, centres[i].y, centres[i].z);
      uvs.push(0.5, v);
      continue;
    }
    isPoint.push(false);
    const twist = ((st.twist ?? 0) * Math.PI) / 180;
    for (let j = 0; j <= radial; j += 1) {
      const theta = (j / radial) * Math.PI * 2 + twist;
      const offset = normals[i].clone().multiplyScalar(Math.cos(theta) * st.rx)
        .add(binormals[i].clone().multiplyScalar(Math.sin(theta) * st.rz));
      const p = centres[i].clone().add(offset);
      positions.push(p.x, p.y, p.z);
      uvs.push(j / radial, v);
    }
  }

  for (let i = 0; i < stations.length - 1; i += 1) {
    const a0 = ringStart[i];
    const b0 = ringStart[i + 1];
    if (isPoint[i] && isPoint[i + 1]) continue;   // two collapsed stations bound nothing
    for (let j = 0; j < radial; j += 1) {
      // Wound so the face normal points radially OUTWARD.
      //
      // Ring vertices advance from `normal` toward `binormal`, and binormal is
      // tangent x normal, so increasing theta runs counter-clockwise seen from the
      // far end of the segment. Taking the ring-to-ring edge first therefore puts
      // the cross product on the inside. Measured as signed volume on the built
      // mesh: every tapered-sweep came out negative -- a torso at -0.0674 and a
      // tail at -0.0044 against a positive ellipsoid head -- so every sweep this
      // generator has ever emitted rendered its back faces, with normals pointing
      // into the solid and every lighting judgement made on the wrong surface.
      if (isPoint[i]) indices.push(a0, b0 + j + 1, b0 + j);
      else if (isPoint[i + 1]) indices.push(a0 + j, a0 + j + 1, b0);
      else indices.push(a0 + j, a0 + j + 1, b0 + j, a0 + j + 1, b0 + j + 1, b0 + j);
    }
  }

  if (sweep.capEnds ?? true) {
    for (const end of [0, stations.length - 1]) {
      if (isPoint[end]) continue;   // a point end is already closed
      const centreIndex = positions.length / 3;
      positions.push(centres[end].x, centres[end].y, centres[end].z);
      uvs.push(0.5, end === 0 ? 0 : 1);
      const base = ringStart[end];
      for (let j = 0; j < radial; j += 1) {
        if (end === 0) indices.push(centreIndex, base + j + 1, base + j);
        else indices.push(centreIndex, base + j, base + j + 1);
      }
    }
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

function hashString(value: string): number {
  let hash = 2166136261;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function readLayerNumber(value: unknown, keys: string[], fallback: number): number {
  if (typeof value === 'number') return value;
  if (value && typeof value === 'object') {
    const record = value as Record<string, unknown>;
    for (const key of keys) {
      if (typeof record[key] === 'number') return record[key] as number;
    }
  }
  return fallback;
}

function hexToRgb(hex: string): [number, number, number] {
  const normalized = /^#[0-9a-f]{3}$/i.test(hex)
    ? '#' + hex.slice(1).split('').map((part) => part + part).join('')
    : hex;
  const value = /^#[0-9a-f]{6}$/i.test(normalized) ? Number.parseInt(normalized.slice(1), 16) : 0x8a7a5f;
  return [clampAlbedoChannel((value >> 16) & 255), clampAlbedoChannel((value >> 8) & 255), clampAlbedoChannel(value & 255)];
}

function materialPalette(spec: SculptMaterialSpec): string[] {
  const palette = spec.colorVariation?.palette;
  if (Array.isArray(palette) && palette.length > 0) return palette.filter((value) => typeof value === 'string');
  const secondary = spec.albedo?.secondary;
  const colors = [spec.baseColor ?? spec.color ?? spec.albedo?.dominant, ...(Array.isArray(secondary) ? secondary : [])];
  return colors.filter((value): value is string => typeof value === 'string' && value.startsWith('#'));
}

function clamp01(value: number): number {
  return Math.max(0, Math.min(1, value));
}

function clampAlbedoChannel(value: number): number {
  return Math.max(30, Math.min(240, Math.round(value)));
}

function clampPbrF0(value: number): number {
  return Math.max(0.02, Math.min(1, value));
}

function clampPbrIor(value: number): number {
  return Math.max(1, Math.min(2.5, value));
}

function clampPbrMetalness(value: number): number {
  return value >= 0.5 ? 1 : 0;
}

function clampedAlbedoColor(spec: SculptMaterialSpec): THREE.Color {
  const source = typeof spec.baseColor === 'string' ? spec.baseColor : '#8A7A5F';
  // setStyle with an explicit SRGBColorSpace, NOT the numeric constructor.
  //
  // `new THREE.Color(r, g, b)` treats its arguments as LINEAR working-space components,
  // while an authored `baseColor` hex is sRGB. Feeding one to the other skipped the
  // transfer function and lifted every dark albedo: #2e2a28, authored as a near-black
  // vinyl, rendered at roughly sRGB 0.46 — a mid grey. The error is largest exactly where
  // it matters most, because the transfer curve is steepest near black.
  return new THREE.Color().setStyle(source, THREE.SRGBColorSpace);
}

function smoothCurve(value: number): number {
  return value * value * (3 - 2 * value);
}

function periodicHash(x: number, y: number, seed: number, periodX: number, periodY: number): number {
  const wrappedX = ((x % periodX) + periodX) % periodX;
  const wrappedY = ((y % periodY) + periodY) % periodY;
  let value = Math.imul(wrappedX + seed * 17, 374761393) ^ Math.imul(wrappedY + seed * 31, 668265263);
  value = Math.imul(value ^ (value >>> 13), 1274126177);
  return ((value ^ (value >>> 16)) >>> 0) / 4294967295;
}

function periodicValueNoise(u: number, v: number, seed: number, periodX: number, periodY: number): number {
  const x = u * periodX;
  const y = v * periodY;
  const x0 = Math.floor(x);
  const y0 = Math.floor(y);
  const tx = smoothCurve(x - x0);
  const ty = smoothCurve(y - y0);
  const a = periodicHash(x0, y0, seed, periodX, periodY);
  const b = periodicHash(x0 + 1, y0, seed, periodX, periodY);
  const c = periodicHash(x0, y0 + 1, seed, periodX, periodY);
  const d = periodicHash(x0 + 1, y0 + 1, seed, periodX, periodY);
  return THREE.MathUtils.lerp(THREE.MathUtils.lerp(a, b, tx), THREE.MathUtils.lerp(c, d, tx), ty);
}

type SurfaceBand = {
  frequency: number;
  amplitude: number;
  stretchX: number;
  stretchY: number;
  ridge: boolean;
};

function surfaceBands(spec: SculptMaterialSpec): SurfaceBand[] {
  const source = Array.isArray(spec.surfaceFrequencyBands) ? spec.surfaceFrequencyBands : [];
  const parsed = source.flatMap((item: unknown) => {
    if (!item || typeof item !== 'object') return [];
    const band = item as Record<string, unknown>;
    const frequency = typeof band.frequency === 'number' ? band.frequency : 0;
    const amplitude = typeof band.amplitude === 'number' ? band.amplitude : 0;
    if (frequency <= 0 || amplitude <= 0) return [];
    const stretch = Array.isArray(band.stretch) ? band.stretch : [1, 1];
    const description = `${String(band.pattern ?? '')} ${String(band.role ?? '')}`.toLowerCase();
    return [{
      frequency,
      amplitude,
      stretchX: typeof stretch[0] === 'number' ? Math.max(0.1, stretch[0]) : 1,
      stretchY: typeof stretch[1] === 'number' ? Math.max(0.1, stretch[1]) : 1,
      ridge: /(ridge|groove|grain|fiber|striated|crack)/.test(description),
    }];
  });
  return parsed.length > 0 ? parsed : [
    { frequency: 2, amplitude: 0.42, stretchX: 1, stretchY: 1, ridge: false },
    { frequency: 12, amplitude: 0.22, stretchX: 1, stretchY: 1, ridge: false },
    { frequency: 56, amplitude: 0.08, stretchX: 1, stretchY: 1, ridge: false },
  ];
}

function sampleSurface(u: number, v: number, bands: SurfaceBand[], seed: number): number {
  let value = 0;
  let weight = 0;
  for (let index = 0; index < bands.length; index += 1) {
    const band = bands[index];
    const periodX = Math.max(1, Math.round(band.frequency * band.stretchX));
    const periodY = Math.max(1, Math.round(band.frequency * band.stretchY));
    let sample = periodicValueNoise(u, v, seed + index * 1013, periodX, periodY);
    if (band.ridge) sample = 1 - Math.abs(sample * 2 - 1);
    value += sample * band.amplitude;
    weight += band.amplitude;
  }
  return weight > 0 ? clamp01(value / weight) : 0.5;
}

function mixPalette(colors: [number, number, number][], value: number): [number, number, number] {
  if (colors.length === 1) return colors[0];
  const scaled = clamp01(value) * (colors.length - 1);
  const index = Math.min(colors.length - 2, Math.floor(scaled));
  const mix = scaled - index;
  const a = colors[index];
  const b = colors[index + 1];
  return [
    Math.round(THREE.MathUtils.lerp(a[0], b[0], mix)),
    Math.round(THREE.MathUtils.lerp(a[1], b[1], mix)),
    Math.round(THREE.MathUtils.lerp(a[2], b[2], mix)),
  ];
}

type ColorGradientStop = { offset: number; color: string };
type ColorGradientSpec = {
  type: 'linear' | 'radial';
  axis: [number, number];
  stops: ColorGradientStop[];
};

function parseRgba(value: string): [number, number, number] {
  const match = /rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/.exec(value);
  if (!match) return [138, 122, 95];
  return [clampAlbedoChannel(Number(match[1])), clampAlbedoChannel(Number(match[2])), clampAlbedoChannel(Number(match[3]))];
}

// Analytical per-pixel gradient sample. The extraction schema's colorGradient carries
// exact rgba(...) stop colors (see extract_part_color_recipe.py), so this samples the
// same trend directly in JS math rather than round-tripping through a Canvas 2D
// createLinearGradient/createRadialGradient object — same visual result, and it composes
// directly with the existing noise/height-correlated colorVariation blend below.
function sampleColorGradient(gradient: ColorGradientSpec, u: number, v: number): [number, number, number] {
  const stops = gradient.stops.length >= 2 ? gradient.stops : [{ offset: 0, color: 'rgba(138,122,95,1)' }, { offset: 1, color: 'rgba(138,122,95,1)' }];
  let t: number;
  if (gradient.type === 'radial') {
    const [cx, cy] = gradient.axis;
    const dx = u - cx;
    const dy = v - cy;
    const maxRadius = Math.max(0.001, Math.hypot(Math.max(cx, 1 - cx), Math.max(cy, 1 - cy)));
    t = clamp01(Math.hypot(dx, dy) / maxRadius);
  } else {
    const [ax, ay] = gradient.axis;
    const projection = (u - 0.5) * ax + (v - 0.5) * ay;
    const maxProjection = 0.5 * (Math.abs(ax) + Math.abs(ay)) || 0.5;
    t = clamp01(projection / maxProjection + 0.5);
  }
  const scaled = t * (stops.length - 1);
  const index = Math.min(stops.length - 2, Math.max(0, Math.floor(scaled)));
  const mix = scaled - index;
  const a = parseRgba(stops[index].color);
  const b = parseRgba(stops[index + 1].color);
  return [
    THREE.MathUtils.lerp(a[0], b[0], mix),
    THREE.MathUtils.lerp(a[1], b[1], mix),
    THREE.MathUtils.lerp(a[2], b[2], mix),
  ];
}

function writePixel(data: Uint8ClampedArray, offset: number, red: number, green: number, blue: number): void {
  data[offset] = Math.max(0, Math.min(255, Math.round(red)));
  data[offset + 1] = Math.max(0, Math.min(255, Math.round(green)));
  data[offset + 2] = Math.max(0, Math.min(255, Math.round(blue)));
  data[offset + 3] = 255;
}

function makeCanvas(size: number): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  return canvas;
}

function createMapTexture(
  canvas: HTMLCanvasElement,
  colorSpace: THREE.ColorSpace,
  spec: SculptMaterialSpec,
  options: ProceduralModelOptions,
): THREE.CanvasTexture {
  const texture = new THREE.CanvasTexture(canvas);
  const projection = spec.textureProjection && typeof spec.textureProjection === 'object' ? spec.textureProjection : {};
  const repeat = Array.isArray(projection.repeat) ? projection.repeat : [2, 2];
  texture.colorSpace = colorSpace;
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(
    typeof repeat[0] === 'number' ? repeat[0] : 2,
    typeof repeat[1] === 'number' ? repeat[1] : 2,
  );
  texture.anisotropy = Math.max(1, Math.round(options.textureAnisotropy ?? projection.anisotropy ?? 8));
  texture.needsUpdate = true;
  return texture;
}

type ProceduralTextureSet = {
  albedo: THREE.Texture;
  roughness: THREE.Texture;
  height: THREE.Texture;
  normal: THREE.Texture;
  ao: THREE.Texture;
  source: 'reference-pixel-extraction' | 'procedural';
};

function referenceMapUrl(spec: SculptMaterialSpec, channel: string): string | null {
  const reference = spec.referencePbr;
  if (!reference || typeof reference !== 'object') return null;
  if (reference.usable === false) return null;
  const confidence = typeof reference.confidence === 'number'
    ? reference.confidence
    : (typeof reference.estimatedFidelity === 'number' ? reference.estimatedFidelity : 0);
  const threshold = typeof reference.targetThreshold === 'number' ? reference.targetThreshold : 0.7;
  if (confidence < threshold) return null;
  const maps = reference.maps;
  if (!maps || typeof maps !== 'object') return null;
  const map = (maps as Record<string, unknown>)[channel];
  if (!map || typeof map !== 'object') return null;
  const record = map as Record<string, unknown>;
  const url = typeof record.url === 'string' && record.url.trim() ? record.url : record.path;
  return typeof url === 'string' && url.trim() ? url : null;
}

function createLoadedMapTexture(
  url: string,
  colorSpace: THREE.ColorSpace,
  spec: SculptMaterialSpec,
  options: ProceduralModelOptions,
): THREE.Texture {
  const texture = new THREE.TextureLoader().load(url);
  const projection = spec.textureProjection && typeof spec.textureProjection === 'object' ? spec.textureProjection : {};
  const repeat = Array.isArray(projection.repeat) ? projection.repeat : [1, 1];
  texture.colorSpace = colorSpace;
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(
    typeof repeat[0] === 'number' ? repeat[0] : 1,
    typeof repeat[1] === 'number' ? repeat[1] : 1,
  );
  texture.anisotropy = Math.max(1, Math.round(options.textureAnisotropy ?? projection.anisotropy ?? 8));
  texture.needsUpdate = true;
  return texture;
}

function makeReferenceTextureSet(spec: SculptMaterialSpec, options: ProceduralModelOptions): ProceduralTextureSet | null {
  const albedo = referenceMapUrl(spec, 'albedo');
  const roughness = referenceMapUrl(spec, 'roughness');
  const height = referenceMapUrl(spec, 'height');
  const normal = referenceMapUrl(spec, 'normal');
  const ao = referenceMapUrl(spec, 'ao');
  if (!albedo || !roughness || !height || !normal || !ao) return null;
  return {
    albedo: createLoadedMapTexture(albedo, THREE.SRGBColorSpace, spec, options),
    roughness: createLoadedMapTexture(roughness, THREE.NoColorSpace, spec, options),
    height: createLoadedMapTexture(height, THREE.NoColorSpace, spec, options),
    normal: createLoadedMapTexture(normal, THREE.NoColorSpace, spec, options),
    ao: createLoadedMapTexture(ao, THREE.NoColorSpace, spec, options),
    source: 'reference-pixel-extraction',
  };
}

function makeProceduralTextureSet(
  id: string,
  spec: SculptMaterialSpec,
  options: ProceduralModelOptions,
): ProceduralTextureSet | null {
  if (typeof document === 'undefined') return null;
  const qualityFirst = (options.qualityPriority ?? 'reference-fidelity') === 'reference-fidelity';
  const requested = options.textureSize ?? spec.textureResolution;
  const requestedSize = typeof requested === 'number' && Number.isFinite(requested)
    ? requested
    : (qualityFirst ? 1024 : 512);
  const size = Math.max(256, Math.min(2048, 2 ** Math.round(Math.log2(requestedSize))));
  const canvases = {
    albedo: makeCanvas(size),
    roughness: makeCanvas(size),
    height: makeCanvas(size),
    normal: makeCanvas(size),
    ao: makeCanvas(size),
  };
  const contexts = {
    albedo: canvases.albedo.getContext('2d'),
    roughness: canvases.roughness.getContext('2d'),
    height: canvases.height.getContext('2d'),
    normal: canvases.normal.getContext('2d'),
    ao: canvases.ao.getContext('2d'),
  };
  if (!contexts.albedo || !contexts.roughness || !contexts.height || !contexts.normal || !contexts.ao) return null;
  const images = {
    albedo: contexts.albedo.createImageData(size, size),
    roughness: contexts.roughness.createImageData(size, size),
    height: contexts.height.createImageData(size, size),
    normal: contexts.normal.createImageData(size, size),
    ao: contexts.ao.createImageData(size, size),
  };
  const seed = hashString(id);
  const bands = surfaceBands(spec);
  const heightField = new Float32Array(size * size);
  const roughnessField = new Float32Array(size * size);
  const palette = materialPalette(spec);
  const fallback = typeof spec.baseColor === 'string' ? spec.baseColor : '#8A7A5F';
  const colors = (palette.length >= 2 ? palette : [fallback, '#6E614B', '#A08F70']).map(hexToRgb);
  const baseRoughness = clamp01(readLayerNumber(spec.roughness, ['base'], 0.76));
  const roughnessVariation = clamp01(readLayerNumber(spec.roughness, ['variation'], 0.18));
  const colorAmplitude = clamp01(readLayerNumber(spec.colorVariation, ['amplitude', 'variation'], 0.18));
  const heightCorrelation = clamp01(readLayerNumber(spec.colorVariation, ['heightCorrelation'], 0.3));
  const colorGradient: ColorGradientSpec | undefined = spec.colorGradient;
  for (let y = 0; y < size; y += 1) {
    const v = y / size;
    for (let x = 0; x < size; x += 1) {
      const u = x / size;
      const index = y * size + x;
      const height = sampleSurface(u, v, bands, seed + 101);
      const roughNoise = sampleSurface(u, v, bands, seed + 7001);
      const colorNoise = sampleSurface(u, v, bands, seed + 15013);
      heightField[index] = height;
      roughnessField[index] = clamp01(baseRoughness + (roughNoise - 0.5) * roughnessVariation * 2);
      let color: [number, number, number];
      if (colorGradient) {
        // Evidence-derived spatial gradient (Plan 1.3 Workstream C) takes priority
        // over the noise-based palette blend below — it is a measured trend, not a guess.
        color = sampleColorGradient(colorGradient, u, v);
      } else {
        const paletteValue = clamp01(
          0.5 + (colorNoise - 0.5) * colorAmplitude * 2 + (height - 0.5) * heightCorrelation
        );
        color = mixPalette(colors, paletteValue);
      }
      writePixel(images.albedo.data, index * 4, color[0], color[1], color[2]);
    }
  }
  const normalStrength = Math.max(0.05, readLayerNumber(spec.normal, ['strength', 'amplitude'], 0.35));
  const aoStrength = clamp01(readLayerNumber(spec.ambientOcclusion, ['cavityStrength', 'strength'], 0.35));
  for (let y = 0; y < size; y += 1) {
    const up = ((y - 1 + size) % size) * size;
    const down = ((y + 1) % size) * size;
    for (let x = 0; x < size; x += 1) {
      const left = (x - 1 + size) % size;
      const right = (x + 1) % size;
      const index = y * size + x;
      const center = heightField[index];
      const dx = (heightField[y * size + right] - heightField[y * size + left]) * normalStrength * 6;
      const dy = (heightField[down + x] - heightField[up + x]) * normalStrength * 6;
      const inverseLength = 1 / Math.sqrt(dx * dx + dy * dy + 1);
      const normalX = -dx * inverseLength;
      const normalY = -dy * inverseLength;
      const normalZ = inverseLength;
      const neighborAverage = (
        heightField[y * size + left] + heightField[y * size + right]
        + heightField[up + x] + heightField[down + x]
      ) * 0.25;
      const cavity = Math.max(0, neighborAverage - center);
      const ao = clamp01(1 - aoStrength * (cavity * 12 + (1 - center) * 0.16));
      const offset = index * 4;
      const heightByte = center * 255;
      const roughnessByte = roughnessField[index] * 255;
      writePixel(images.height.data, offset, heightByte, heightByte, heightByte);
      writePixel(images.roughness.data, offset, roughnessByte, roughnessByte, roughnessByte);
      writePixel(
        images.normal.data, offset,
        (normalX * 0.5 + 0.5) * 255,
        (normalY * 0.5 + 0.5) * 255,
        (normalZ * 0.5 + 0.5) * 255,
      );
      writePixel(images.ao.data, offset, ao * 255, ao * 255, ao * 255);
    }
  }
  contexts.albedo.putImageData(images.albedo, 0, 0);
  contexts.roughness.putImageData(images.roughness, 0, 0);
  contexts.height.putImageData(images.height, 0, 0);
  contexts.normal.putImageData(images.normal, 0, 0);
  contexts.ao.putImageData(images.ao, 0, 0);
  return {
    albedo: createMapTexture(canvases.albedo, THREE.SRGBColorSpace, spec, options),
    roughness: createMapTexture(canvases.roughness, THREE.NoColorSpace, spec, options),
    height: createMapTexture(canvases.height, THREE.NoColorSpace, spec, options),
    normal: createMapTexture(canvases.normal, THREE.NoColorSpace, spec, options),
    ao: createMapTexture(canvases.ao, THREE.NoColorSpace, spec, options),
    source: 'procedural',
  };
}

function createSculptMaterial(id: string, spec: SculptMaterialSpec, options: ProceduralModelOptions, denseComponent = false): THREE.MeshPhysicalMaterial {
  // A material that declares -- with evidence -- that its subject carries no texture
  // detail gets NO texture set. Synthesising one anyway is not a harmless default: the
  // branch below then forces color to white and roughness to 1 and reads both from the
  // generated maps, so the authored albedo and the reference-derived roughness are both
  // discarded, and the model gains mottling the reference does not have. Measured on the
  // tuxedo cat, whose black fur rendered as speckled grey-and-white from a palette that
  // only ever described two flat regions.
  const textureless = (spec.textureless as { declared?: boolean } | undefined)?.declared === true;
  const textures = textureless
    ? null
    : makeReferenceTextureSet(spec, options) ?? makeProceduralTextureSet(id, spec, options);
  const material = new THREE.MeshPhysicalMaterial({
    color: textures ? 0xffffff : clampedAlbedoColor(spec),
    roughness: textures ? 1 : clamp01(readLayerNumber(spec.roughness, ['base'], 0.76)),
    metalness: clampPbrMetalness(readLayerNumber(spec.metalness, ['base'], 0.0)),
    clearcoat: clamp01(readLayerNumber(spec.clearcoat, ['base', 'amount'], 0)),
    clearcoatRoughness: clamp01(readLayerNumber(spec.clearcoatRoughness, ['base'], 0.25)),
    transmission: clamp01(readLayerNumber(spec.transmission, ['base', 'amount'], 0)),
    ior: clampPbrIor(readLayerNumber(spec.ior, ['base', 'value'], 1.5)),
    thickness: Math.max(0, readLayerNumber(spec.thickness, ['base', 'amount'], 0)),
    attenuationDistance: Math.max(0.001, readLayerNumber(spec.attenuationDistance, ['base', 'value'], Infinity)),
    attenuationColor: new THREE.Color(typeof spec.attenuationColor === 'string' ? spec.attenuationColor : '#ffffff'),
    sheen: clamp01(readLayerNumber(spec.sheen, ['base', 'amount'], 0)),
    sheenColor: new THREE.Color(typeof spec.sheenColor === 'string' ? spec.sheenColor : '#ffffff'),
    sheenRoughness: clamp01(readLayerNumber(spec.sheenRoughness, ['base'], 1.0)),
    iridescence: clamp01(readLayerNumber(spec.iridescence, ['base', 'amount'], 0)),
    iridescenceIOR: clampPbrIor(readLayerNumber(spec.iridescenceIOR, ['base', 'value'], 1.3)),
    anisotropy: clamp01(readLayerNumber(spec.anisotropy, ['base', 'amount'], 0)),
    anisotropyRotation: readLayerNumber(spec.anisotropy, ['rotation'], 0),
    specularIntensity: clampPbrF0(readLayerNumber(spec.specularF0 ?? spec.f0 ?? spec.specularIntensity, ['base', 'value'], 1.0)),
    specularColor: new THREE.Color(typeof spec.specularColor === 'string' ? spec.specularColor : '#ffffff'),
    emissive: new THREE.Color(typeof spec.emissive === 'string' ? spec.emissive : '#000000'),
    emissiveIntensity: Math.max(0, readLayerNumber(spec.emissiveIntensity, ['base'], 1.0)),
    opacity: clamp01(readLayerNumber(spec.opacity, ['base'], 1)),
    transparent: readLayerNumber(spec.transmission, ['base', 'amount'], 0) > 0 || readLayerNumber(spec.opacity, ['base'], 1) < 1,
    alphaTest: Math.max(0, readLayerNumber(spec.alpha, ['cutoff', 'alphaTest'], 0)),
    wireframe: options.wireframe ?? false,
    side: spec.doubleSided === true ? THREE.DoubleSide : THREE.FrontSide,
    flatShading: spec.flatShading === true,
  });
  if (textures) {
    material.map = textures.albedo;
    material.roughnessMap = textures.roughness;
    material.normalMap = textures.normal;
    material.normalScale.setScalar(Math.max(0.05, readLayerNumber(spec.normal, ['strength', 'amplitude'], 0.35)));
    material.aoMap = textures.ao;
    material.aoMap.channel = 0;
    material.aoMapIntensity = readLayerNumber(spec.ambientOcclusion, ['cavityStrength', 'strength'], 0.35);
    const denseMesh = denseComponent || spec.denseMesh === true || spec.geometryDensity === 'dense' || spec.topologyClass === 'dense';
    const bumpScale = Math.max(0, readLayerNumber(spec.bump, ['amplitude', 'strength'], 0));
    const effectiveBumpScale = denseMesh ? Math.max(0.05, bumpScale) : bumpScale;
    if (effectiveBumpScale > 0) {
      material.bumpMap = textures.height;
      material.bumpScale = effectiveBumpScale;
    }
    const displacementScale = Math.max(0, readLayerNumber(spec.displacement, ['amplitude', 'strength'], 0));
    const effectiveDisplacementScale = denseMesh ? Math.max(0.005, displacementScale) : displacementScale;
    if (effectiveDisplacementScale > 0) {
      material.displacementMap = textures.height;
      material.displacementScale = effectiveDisplacementScale;
      material.displacementBias = -effectiveDisplacementScale * 0.5;
    }
  }
  material.envMapIntensity = readLayerNumber(spec, ['envMapIntensity'], 0.8);
  material.userData.sculptMaterial = spec;
  material.userData.proceduralMapsIndependent = true;
  material.userData.pbrConstraints = { albedoRange: [30, 240], binaryMetalness: true, f0Range: [0.02, 1], iorRange: [1, 2.5] };
  material.userData.pbrTextureSource = textures?.source ?? 'flat-fallback';
  material.userData.referencePbr = spec.referencePbr ?? null;
  material.userData.referenceMaterialId = spec.referenceMaterialId ?? spec.materialReference?.profileId ?? null;
  material.userData.materialEvidence = spec.materialEvidence ?? null;
  material.userData.validationViews = spec.materialReference?.validationViews ?? [];
  material.needsUpdate = true;
  return material;
}

type AttachmentEndpoint = {
  start: THREE.Vector3;
  midpoint: THREE.Vector3;
  quaternion: THREE.Quaternion;
  length: number;
  baseRadius: number;
  endRadius: number;
};

function readVector3(value: unknown, fallback: [number, number, number]): THREE.Vector3 {
  if (Array.isArray(value) && value.length === 3 && value.every((item) => typeof item === 'number')) {
    return new THREE.Vector3(value[0], value[1], value[2]);
  }
  return new THREE.Vector3(fallback[0], fallback[1], fallback[2]);
}

function readNumber(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function makeAttachmentEndpoint(attachment: unknown): AttachmentEndpoint | null {
  if (!attachment || typeof attachment !== 'object') return null;
  const record = attachment as Record<string, unknown>;
  const start = readVector3(record.localStart, [0, 0, 0]);
  const end = readVector3(record.localEnd, [0, 1, 0]);
  const delta = end.clone().sub(start);
  const length = delta.length();
  if (length <= 0.0001) return null;
  const direction = delta.clone().normalize();
  const quaternion = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction);
  const baseRadius = Math.max(0.005, readNumber(record.baseRadius, 0.06));
  const endRadius = Math.max(0.003, readNumber(record.endRadius, baseRadius * 0.55));
  return {
    start,
    midpoint: delta.multiplyScalar(0.5),
    quaternion,
    length,
    baseRadius,
    endRadius,
  };
}

// Generated from ObjectSculptSpec target: RES-12M rescue helicopter
// Sculpt build pass: blockout
// This factory is intentionally pass-gated. Finish browser screenshot review before unlocking deeper passes.
export function createRES12MRescueHelicopterModel(options: ProceduralModelOptions = {}): THREE.Group {
  const root = new THREE.Group();
  root.name = "RES-12M rescue helicopter";
  root.userData.reconstructionEvidence = {"itemFamily": null, "subtype": null, "componentAdapter": null, "route": null, "exactnessTier": null, "referenceCamera": {"solved": false, "fovDegrees": 40.0, "aspect": 1.0, "orientation": {"yaw": 0.0, "pitch": 0.0, "roll": 0.0}, "positionHint": [0.0, 0.0, 3.0], "note": "For likeness work, solve the reference camera (forge/stage1_intake/solve_camera_pose.py) so the review render aligns with the photo and the reference can be projected. Confirm by overlay review."}, "approximationNotes": []};
  root.userData.materialPipeline = {};
  root.userData.materialReferenceRegistry = null;

  const materialMap: Record<string, THREE.Material> = {};
  materialMap["hullPaint"] = createSculptMaterial(
    "hullPaint",
    {"id": "hullPaint", "name": "Grey airframe paint", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#A3A9AE", "color": "#A3A9AE", "albedo": {"dominant": "#BE3C19", "secondary": ["#BD4429", "#CAA093", "#B16552"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_albedo.png", "url": "hullpaint_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#BE3C19", "#BD4429", "#CAA093", "#B16552", "#272420"], "pattern": "reference-derived pixel palette", "amplitude": 0.15, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.405, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.15, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.055, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.68, "variation": 0.05, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_roughness.png", "url": "hullpaint_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.1, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.156, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_normal.png", "url": "hullpaint_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_height.png", "url": "hullpaint_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.01, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_height.png", "url": "hullpaint_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_ao.png", "url": "hullpaint_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.15, "scratches": [], "chips": []}, "dirt": {"amount": 0.2, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "panel-seams", "description": "dark panel lines and rivet rows", "confidence": 0.7}, {"id": "oil-streaks", "description": "dirt streaks behind panels", "confidence": 0.5}, {"id": "hullPaint-wear", "description": "worn paint edges", "confidence": 0.5}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/hullPaint.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.711, "estimatedFidelity": 0.711, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_albedo.png", "url": "hullpaint_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_roughness.png", "url": "hullpaint_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_height.png", "url": "hullpaint_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_normal.png", "url": "hullpaint_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/hullPaint/hullpaint_ao.png", "url": "hullpaint_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 340, "sourceHeight": 320, "mapSize": 1024, "cropBBoxPixels": {"x": 0, "y": 0, "width": 340, "height": 320}, "mask": {"backgroundColor": "#9D3938", "backgroundNoise": 136.488, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.0404}, "mapStats": {"valueRange": 0.3575, "heightP90Gradient": 0.0, "roughnessBase": 0.68, "roughnessVariation": 0.05, "normalStrength": 0.156, "blurRadius": 21}, "palette": ["#BE3C19", "#BD4429", "#CAA093", "#B16552", "#272420"]}, "warnings": ["foreground mask is very small", "single-image inverse rendering cannot prove true physical PBR; confidence is capped", "low high-frequency detail weakens normal/roughness inference"]}},
    options
  );
  materialMap["glassTint"] = createSculptMaterial(
    "glassTint",
    {"id": "glassTint", "name": "Tinted glass", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#1A2128", "color": "#1A2128", "albedo": {"dominant": "#252626", "secondary": ["#383938", "#454544", "#2E2F2E"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_albedo.png", "url": "glasstint_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#252626", "#383938", "#454544", "#2E2F2E", "#0C0B09"], "pattern": "reference-derived pixel palette", "amplitude": 0.08, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.335, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.264, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.12, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.681, "variation": 0.05, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_roughness.png", "url": "glasstint_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.2, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.188, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_normal.png", "url": "glasstint_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_height.png", "url": "glasstint_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.012, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_height.png", "url": "glasstint_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_ao.png", "url": "glasstint_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.0, "scratches": [], "chips": []}, "dirt": {"amount": 0.05, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "glass-frame", "description": "dark rubber frame edge", "confidence": 0.6}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/glassTint.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.831, "estimatedFidelity": 0.831, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_albedo.png", "url": "glasstint_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_roughness.png", "url": "glasstint_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_height.png", "url": "glasstint_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_normal.png", "url": "glasstint_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/glassTint/glasstint_ao.png", "url": "glasstint_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 160, "sourceHeight": 280, "mapSize": 1024, "cropBBoxPixels": {"x": 5, "y": 0, "width": 155, "height": 280}, "mask": {"backgroundColor": "#BFBFBD", "backgroundNoise": 82.012, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.4009}, "mapStats": {"valueRange": 0.1558, "heightP90Gradient": 0.02718, "roughnessBase": 0.681, "roughnessVariation": 0.05, "normalStrength": 0.188, "blurRadius": 21}, "palette": ["#252626", "#383938", "#454544", "#2E2F2E", "#0C0B09"]}, "warnings": ["single-image inverse rendering cannot prove true physical PBR; confidence is capped", "low value range weakens height/roughness inference"]}},
    options
  );
  materialMap["blackRubber"] = createSculptMaterial(
    "blackRubber",
    {"id": "blackRubber", "name": "Rubber / black plastic", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#16181A", "color": "#16181A", "albedo": {"dominant": "#0C0D0D", "secondary": ["#020303", "#1A1B19", "#2F2E2B"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_albedo.png", "url": "blackrubber_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#0C0D0D", "#020303", "#1A1B19", "#2F2E2B", "#4D4D4A"], "pattern": "reference-derived pixel palette", "amplitude": 0.119, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.379, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.35, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.14, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.703, "variation": 0.098, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_roughness.png", "url": "blackrubber_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.0, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.228, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_normal.png", "url": "blackrubber_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_height.png", "url": "blackrubber_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.027, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_height.png", "url": "blackrubber_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_ao.png", "url": "blackrubber_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.15, "scratches": [], "chips": []}, "dirt": {"amount": 0.2, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "blackRubber-wear", "description": "edge wear and dirt in seams", "confidence": 0.6}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/blackRubber.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.829, "estimatedFidelity": 0.829, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_albedo.png", "url": "blackrubber_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_roughness.png", "url": "blackrubber_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_height.png", "url": "blackrubber_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_normal.png", "url": "blackrubber_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/blackRubber/blackrubber_ao.png", "url": "blackrubber_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 260, "sourceHeight": 200, "mapSize": 1024, "cropBBoxPixels": {"x": 0, "y": 0, "width": 260, "height": 200}, "mask": {"backgroundColor": "#8C8E94", "backgroundNoise": 41.857, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.8267}, "mapStats": {"valueRange": 0.2827, "heightP90Gradient": 0.061, "roughnessBase": 0.703, "roughnessVariation": 0.098, "normalStrength": 0.228, "blurRadius": 21}, "palette": ["#0C0D0D", "#020303", "#1A1B19", "#2F2E2B", "#4D4D4A"]}, "warnings": ["single-image inverse rendering cannot prove true physical PBR; confidence is capped"]}},
    options
  );
  materialMap["bareMetal"] = createSculptMaterial(
    "bareMetal",
    {"id": "bareMetal", "name": "Bare steel / aluminium", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#8B9096", "color": "#8B9096", "albedo": {"dominant": "#A5A19A", "secondary": ["#454442", "#837E78", "#1B1B1A"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_albedo.png", "url": "baremetal_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#A5A19A", "#454442", "#837E78", "#1B1B1A", "#CECBC8"], "pattern": "reference-derived pixel palette", "amplitude": 0.289, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.52, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.35, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.14, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.683, "variation": 0.09, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_roughness.png", "url": "baremetal_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.85, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.218, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_normal.png", "url": "baremetal_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_height.png", "url": "baremetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.024, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_height.png", "url": "baremetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_ao.png", "url": "baremetal_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.25, "scratches": [], "chips": []}, "dirt": {"amount": 0.2, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "bareMetal-wear", "description": "edge wear and dirt in seams", "confidence": 0.6}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/bareMetal.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.86, "estimatedFidelity": 0.86, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_albedo.png", "url": "baremetal_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_roughness.png", "url": "baremetal_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_height.png", "url": "baremetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_normal.png", "url": "baremetal_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bareMetal/baremetal_ao.png", "url": "baremetal_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 380, "sourceHeight": 180, "mapSize": 1024, "cropBBoxPixels": {"x": 0, "y": 4, "width": 380, "height": 176}, "mask": {"backgroundColor": "#D6D7D4", "backgroundNoise": 5.099, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.3922}, "mapStats": {"valueRange": 0.6885, "heightP90Gradient": 0.05264, "roughnessBase": 0.683, "roughnessVariation": 0.09, "normalStrength": 0.218, "blurRadius": 21}, "palette": ["#A5A19A", "#454442", "#837E78", "#1B1B1A", "#CECBC8"]}, "warnings": ["single-image inverse rendering cannot prove true physical PBR; confidence is capped"]}},
    options
  );
  materialMap["darkMetal"] = createSculptMaterial(
    "darkMetal",
    {"id": "darkMetal", "name": "Dark louvred metal", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#34383C", "color": "#34383C", "albedo": {"dominant": "#010102", "secondary": ["#060708", "#675F55", "#0F1112"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_albedo.png", "url": "darkmetal_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#010102", "#060708", "#675F55", "#0F1112", "#222324"], "pattern": "reference-derived pixel palette", "amplitude": 0.17, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.422, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.224, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.097, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.683, "variation": 0.05, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_roughness.png", "url": "darkmetal_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.6, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.177, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_normal.png", "url": "darkmetal_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_height.png", "url": "darkmetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.01, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_height.png", "url": "darkmetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_ao.png", "url": "darkmetal_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.15, "scratches": [], "chips": []}, "dirt": {"amount": 0.2, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "darkMetal-wear", "description": "edge wear and dirt in seams", "confidence": 0.6}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/darkMetal.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.86, "estimatedFidelity": 0.86, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_albedo.png", "url": "darkmetal_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_roughness.png", "url": "darkmetal_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_height.png", "url": "darkmetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_normal.png", "url": "darkmetal_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/darkMetal/darkmetal_ao.png", "url": "darkmetal_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 230, "sourceHeight": 260, "mapSize": 1024, "cropBBoxPixels": {"x": 0, "y": 10, "width": 209, "height": 250}, "mask": {"backgroundColor": "#828287", "backgroundNoise": 155.502, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.1685}, "mapStats": {"valueRange": 0.4049, "heightP90Gradient": 0.01761, "roughnessBase": 0.683, "roughnessVariation": 0.05, "normalStrength": 0.177, "blurRadius": 21}, "palette": ["#010102", "#060708", "#675F55", "#0F1112", "#222324"]}, "warnings": ["single-image inverse rendering cannot prove true physical PBR; confidence is capped"]}},
    options
  );
  materialMap["burntMetal"] = createSculptMaterial(
    "burntMetal",
    {"id": "burntMetal", "name": "Burnt exhaust metal", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#5A4A3E", "color": "#5A4A3E", "albedo": {"dominant": "#413931", "secondary": ["#574B42", "#7A6B60", "#070605"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_albedo.png", "url": "burntmetal_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#413931", "#574B42", "#7A6B60", "#070605", "#A59487"], "pattern": "reference-derived pixel palette", "amplitude": 0.25, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.488, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.184, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.075, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.68, "variation": 0.05, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_roughness.png", "url": "burntmetal_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.7, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.166, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_normal.png", "url": "burntmetal_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_height.png", "url": "burntmetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.01, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_height.png", "url": "burntmetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_ao.png", "url": "burntmetal_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.3, "scratches": [], "chips": []}, "dirt": {"amount": 0.4, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "burntMetal-wear", "description": "edge wear and dirt in seams", "confidence": 0.6}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/burntMetal.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.817, "estimatedFidelity": 0.817, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_albedo.png", "url": "burntmetal_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_roughness.png", "url": "burntmetal_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_height.png", "url": "burntmetal_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_normal.png", "url": "burntmetal_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/burntMetal/burntmetal_ao.png", "url": "burntmetal_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 160, "sourceHeight": 120, "mapSize": 1024, "cropBBoxPixels": {"x": 0, "y": 0, "width": 160, "height": 120}, "mask": {"backgroundColor": "#908F8B", "backgroundNoise": 193.414, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.1914}, "mapStats": {"valueRange": 0.5951, "heightP90Gradient": 0.00818, "roughnessBase": 0.68, "roughnessVariation": 0.05, "normalStrength": 0.166, "blurRadius": 21}, "palette": ["#413931", "#574B42", "#7A6B60", "#070605", "#A59487"]}, "warnings": ["single-image inverse rendering cannot prove true physical PBR; confidence is capped", "low high-frequency detail weakens normal/roughness inference"]}},
    options
  );
  materialMap["bladeGrey"] = createSculptMaterial(
    "bladeGrey",
    {"id": "bladeGrey", "name": "Rotor blade finish", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#6C7278", "color": "#6C7278", "albedo": {"dominant": "#8D8C89", "secondary": ["#434546", "#202222", "#6C6C6B"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_albedo.png", "url": "bladegrey_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#8D8C89", "#434546", "#202222", "#6C6C6B", "#B1B1AF"], "pattern": "reference-derived pixel palette", "amplitude": 0.255, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.492, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.35, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.14, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.681, "variation": 0.095, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_roughness.png", "url": "bladegrey_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.2, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.219, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_normal.png", "url": "bladegrey_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_height.png", "url": "bladegrey_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.024, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_height.png", "url": "bladegrey_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_ao.png", "url": "bladegrey_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.15, "scratches": [], "chips": []}, "dirt": {"amount": 0.2, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "bladeGrey-wear", "description": "edge wear and dirt in seams", "confidence": 0.6}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/bladeGrey.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.86, "estimatedFidelity": 0.86, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_albedo.png", "url": "bladegrey_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_roughness.png", "url": "bladegrey_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_height.png", "url": "bladegrey_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_normal.png", "url": "bladegrey_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/bladeGrey/bladegrey_ao.png", "url": "bladegrey_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 120, "sourceHeight": 380, "mapSize": 1024, "cropBBoxPixels": {"x": 0, "y": 0, "width": 120, "height": 380}, "mask": {"backgroundColor": "#D7D8D5", "backgroundNoise": 16.031, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.4059}, "mapStats": {"valueRange": 0.6064, "heightP90Gradient": 0.05334, "roughnessBase": 0.681, "roughnessVariation": 0.095, "normalStrength": 0.219, "blurRadius": 21}, "palette": ["#8D8C89", "#434546", "#202222", "#6C6C6B", "#B1B1AF"]}, "warnings": ["single-image inverse rendering cannot prove true physical PBR; confidence is capped"]}},
    options
  );
  materialMap["orangeStripe"] = createSculptMaterial(
    "orangeStripe",
    {"id": "orangeStripe", "name": "Orange livery stripe", "type": "standard", "shaderModel": "MeshStandardMaterial / PBR approximation", "baseColor": "#E4572E", "color": "#E4572E", "albedo": {"dominant": "#C04627", "secondary": ["#B6492D", "#CEA699", "#AD6652"], "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.", "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_albedo.png", "url": "orangestripe_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}}, "colorVariation": {"palette": ["#C04627", "#B6492D", "#CEA699", "#AD6652", "#24201B"], "pattern": "reference-derived pixel palette", "amplitude": 0.142, "heightCorrelation": 0.42}, "textureResolution": 1024, "textureProjection": {"mode": "uv", "repeat": [2.0, 2.0], "anisotropy": 8, "texelDensityIntent": "Preserve stable world/object-scale detail; do not stretch micro detail with component scale."}, "surfaceFrequencyBands": [{"id": "macro", "frequency": 2.0, "amplitude": 0.399, "role": "reference-derived broad albedo and height breakup"}, {"id": "meso", "frequency": 14.0, "amplitude": 0.3, "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters"}, {"id": "micro", "frequency": 72.0, "amplitude": 0.14, "role": "reference-derived micro highlight breakup under grazing light"}], "roughness": {"base": 0.682, "variation": 0.058, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_roughness.png", "url": "orangestripe_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother"}, "metalness": {"base": 0.0, "variation": 0.05}, "normal": {"pattern": "reference-derived height-gradient normal map", "strength": 0.198, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_normal.png", "url": "orangestripe_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "heightSource": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_height.png", "url": "orangestripe_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "space": "tangent"}, "bump": {"pattern": "reference-derived height field", "amplitude": 0.016, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_height.png", "url": "orangestripe_height.png", "channel": "height", "source": "reference-pixel-extraction"}}, "displacement": {"pattern": "none", "amplitude": 0.0, "scale": 1.0, "silhouetteAffects": false}, "ambientOcclusion": {"cavityStrength": 0.38, "contactShadowBias": 0.35, "map": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_ao.png", "url": "orangestripe_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}, "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot."}, "wear": {"edgeWear": 0.15, "scratches": [], "chips": []}, "dirt": {"amount": 0.2, "cavityBias": 0.6, "color": "#2F2A22"}, "localOverrides": [{"id": "orangeStripe-wear", "description": "edge wear and dirt in seams", "confidence": 0.6}, {"id": "reference-pbr-pixel-evidence", "type": "material-map-evidence", "evidenceRefs": ["full-object"], "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison."}], "shaderNotes": ["Prefer MeshPhysicalMaterial when clearcoat, sheen, transmission, or thin-surface response is observed; otherwise use MeshStandardMaterial-compatible PBR channels.", "Generate albedo, roughness, height/normal, and AO independently; never alias albedo into roughness.", "Use normal/bump/displacement only when they map to observed surface relief.", "Use displacement geometry when the observed relief changes the close-up silhouette; texture-only relief is insufficient there.", "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.", "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps."], "notes": "Replace with image-derived color, roughness, noise, and edge-wear notes.", "referencePbr": {"version": "1.0", "sourceImage": "/home/user/m-file/test-img2threejs/res12m/crops/orangeStripe.png", "extractor": "stage1_intake/extract_pbr_evidence.py", "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry", "usable": true, "verdict": "pass", "confidence": 0.86, "estimatedFidelity": 0.86, "targetThreshold": 0.5, "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.", "maps": {"albedo": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_albedo.png", "url": "orangestripe_albedo.png", "channel": "albedo", "source": "reference-pixel-extraction"}, "roughness": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_roughness.png", "url": "orangestripe_roughness.png", "channel": "roughness", "source": "reference-pixel-extraction"}, "height": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_height.png", "url": "orangestripe_height.png", "channel": "height", "source": "reference-pixel-extraction"}, "normal": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_normal.png", "url": "orangestripe_normal.png", "channel": "normal", "source": "reference-pixel-extraction"}, "ao": {"path": "/home/user/m-file/test-img2threejs/res12m/pbr/orangeStripe/orangestripe_ao.png", "url": "orangestripe_ao.png", "channel": "ao", "source": "reference-pixel-extraction"}}, "diagnostics": {"sourceWidth": 240, "sourceHeight": 60, "mapSize": 1024, "cropBBoxPixels": {"x": 0, "y": 0, "width": 240, "height": 60}, "mask": {"backgroundColor": "#B04E49", "backgroundNoise": 101.045, "transparentPixelFraction": 0.0, "foregroundCoverage": 0.6027}, "mapStats": {"valueRange": 0.3386, "heightP90Gradient": 0.03582, "roughnessBase": 0.682, "roughnessVariation": 0.058, "normalStrength": 0.198, "blurRadius": 21}, "palette": ["#C04627", "#B6492D", "#CEA699", "#AD6652", "#24201B"]}, "warnings": ["single-image inverse rendering cannot prove true physical PBR; confidence is capped"]}},
    options
  );

  const nodes: Record<string, THREE.Object3D> = { root };
  const meshes: Record<string, THREE.Mesh> = {};
  const sockets: Record<string, THREE.Object3D> = {};
  const colliders: Record<string, unknown> = {};
  const destructionGroups: Record<string, THREE.Object3D[]> = {};

  const endpoint_fuselage_0 = makeAttachmentEndpoint(null);
  const node_fuselage_0 = new THREE.Group();
  node_fuselage_0.name = "Fuselage (nose + cabin)__pivot";
  node_fuselage_0.scale.set(1, 1, 1);
  if (endpoint_fuselage_0) {
    node_fuselage_0.position.copy(endpoint_fuselage_0.start);
    node_fuselage_0.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_fuselage_0.position.set(0.0, 0.0, 0.0);
    node_fuselage_0.rotation.set(0.0, 0.0, 0.0);
  }
  node_fuselage_0.userData.sculptComponent = {"id": "fuselage", "name": "Fuselage (nose + cabin)", "level": "macro", "role": "body", "importance": 1.0, "confidence": 0.7, "primitive": "tapered-sweep", "topologyClass": "continuous-sculpt", "topologyRationale": "Rigid vehicle part; continuous lofted skin.", "geometryDescriptor": {"topologyIntent": "lofted oval fuselage from blueprint profile, rounded nose sloping to chin", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry", "taperedSweep": {"stations": [{"position": [4.93, 1.265, 0.0], "rx": 0.0, "rz": 0.0}, {"position": [4.841, 1.28, 0.0], "rx": 0.135, "rz": 0.152}, {"position": [4.722, 1.305, 0.0], "rx": 0.3, "rz": 0.268}, {"position": [4.574, 1.343, 0.0], "rx": 0.484, "rz": 0.408}, {"position": [4.395, 1.393, 0.0], "rx": 0.676, "rz": 0.544}, {"position": [4.188, 1.47, 0.0], "rx": 0.82, "rz": 0.695}, {"position": [3.965, 1.563, 0.0], "rx": 0.94, "rz": 0.841}, {"position": [3.742, 1.662, 0.0], "rx": 1.02, "rz": 0.964}, {"position": [3.445, 1.783, 0.0], "rx": 1.1, "rz": 1.097}, {"position": [2.999, 1.92, 0.0], "rx": 1.175, "rz": 1.24}, {"position": [1.96, 1.839, 0.0], "rx": 1.25, "rz": 1.159}, {"position": [0.772, 1.79, 0.0], "rx": 1.261, "rz": 1.11}, {"position": [-0.268, 1.79, 0.0], "rx": 1.27, "rz": 1.11}, {"position": [-1.307, 1.79, 0.0], "rx": 1.221, "rz": 1.11}, {"position": [-2.495, 1.84, 0.0], "rx": 1.0, "rz": 1.06}, {"position": [-3.386, 1.875, 0.0], "rx": 0.8, "rz": 0.975}], "radialSegments": 32}}, "parent": null, "attachment": null, "dimensions": {"width": 10.1, "height": 2.5, "depth": 2.5, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "fuselage-panel-seams", "description": "Panel seam grooves along cabin, door and nose", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "seam line"}, {"id": "nose-lip-line", "description": "Fine seam line around the nose cap", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "seam line"}, {"id": "nose-fairing-bevel", "description": "Soft chamfer where nose cap meets cabin", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_fuselage_0.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["root"] ?? root).add(node_fuselage_0);
  nodes["fuselage"] = node_fuselage_0;
  const mesh_fuselage_0Geometry = endpoint_fuselage_0
    ? new THREE.CylinderGeometry(endpoint_fuselage_0.endRadius, endpoint_fuselage_0.baseRadius, endpoint_fuselage_0.length, 32, 12)
    : buildTaperedSweepGeometry({"stations": [{"position": [4.93, 1.265, 0.0], "rx": 0.0, "rz": 0.0}, {"position": [4.841, 1.28, 0.0], "rx": 0.135, "rz": 0.152}, {"position": [4.722, 1.305, 0.0], "rx": 0.3, "rz": 0.268}, {"position": [4.574, 1.343, 0.0], "rx": 0.484, "rz": 0.408}, {"position": [4.395, 1.393, 0.0], "rx": 0.676, "rz": 0.544}, {"position": [4.188, 1.47, 0.0], "rx": 0.82, "rz": 0.695}, {"position": [3.965, 1.563, 0.0], "rx": 0.94, "rz": 0.841}, {"position": [3.742, 1.662, 0.0], "rx": 1.02, "rz": 0.964}, {"position": [3.445, 1.783, 0.0], "rx": 1.1, "rz": 1.097}, {"position": [2.999, 1.92, 0.0], "rx": 1.175, "rz": 1.24}, {"position": [1.96, 1.839, 0.0], "rx": 1.25, "rz": 1.159}, {"position": [0.772, 1.79, 0.0], "rx": 1.261, "rz": 1.11}, {"position": [-0.268, 1.79, 0.0], "rx": 1.27, "rz": 1.11}, {"position": [-1.307, 1.79, 0.0], "rx": 1.221, "rz": 1.11}, {"position": [-2.495, 1.84, 0.0], "rx": 1.0, "rz": 1.06}, {"position": [-3.386, 1.875, 0.0], "rx": 0.8, "rz": 0.975}], "radialSegments": 32});
  if (!endpoint_fuselage_0) {
    mesh_fuselage_0Geometry.scale(1.0, 1.0, 1.0);
  }
  const mesh_fuselage_0 = new THREE.Mesh(
    mesh_fuselage_0Geometry,
    materialMap["hullPaint"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_fuselage_0.name = "Fuselage (nose + cabin)";
  if (endpoint_fuselage_0) {
    mesh_fuselage_0.position.copy(endpoint_fuselage_0.midpoint);
    mesh_fuselage_0.quaternion.copy(endpoint_fuselage_0.quaternion);
  }
  mesh_fuselage_0.castShadow = options.castShadow ?? true;
  mesh_fuselage_0.receiveShadow = options.receiveShadow ?? true;
  mesh_fuselage_0.userData.sculptComponent = {"id": "fuselage", "name": "Fuselage (nose + cabin)", "level": "macro", "role": "body", "importance": 1.0, "confidence": 0.7, "primitive": "tapered-sweep", "topologyClass": "continuous-sculpt", "topologyRationale": "Rigid vehicle part; continuous lofted skin.", "geometryDescriptor": {"topologyIntent": "lofted oval fuselage from blueprint profile, rounded nose sloping to chin", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry", "taperedSweep": {"stations": [{"position": [4.93, 1.265, 0.0], "rx": 0.0, "rz": 0.0}, {"position": [4.841, 1.28, 0.0], "rx": 0.135, "rz": 0.152}, {"position": [4.722, 1.305, 0.0], "rx": 0.3, "rz": 0.268}, {"position": [4.574, 1.343, 0.0], "rx": 0.484, "rz": 0.408}, {"position": [4.395, 1.393, 0.0], "rx": 0.676, "rz": 0.544}, {"position": [4.188, 1.47, 0.0], "rx": 0.82, "rz": 0.695}, {"position": [3.965, 1.563, 0.0], "rx": 0.94, "rz": 0.841}, {"position": [3.742, 1.662, 0.0], "rx": 1.02, "rz": 0.964}, {"position": [3.445, 1.783, 0.0], "rx": 1.1, "rz": 1.097}, {"position": [2.999, 1.92, 0.0], "rx": 1.175, "rz": 1.24}, {"position": [1.96, 1.839, 0.0], "rx": 1.25, "rz": 1.159}, {"position": [0.772, 1.79, 0.0], "rx": 1.261, "rz": 1.11}, {"position": [-0.268, 1.79, 0.0], "rx": 1.27, "rz": 1.11}, {"position": [-1.307, 1.79, 0.0], "rx": 1.221, "rz": 1.11}, {"position": [-2.495, 1.84, 0.0], "rx": 1.0, "rz": 1.06}, {"position": [-3.386, 1.875, 0.0], "rx": 0.8, "rz": 0.975}], "radialSegments": 32}}, "parent": null, "attachment": null, "dimensions": {"width": 10.1, "height": 2.5, "depth": 2.5, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "fuselage-panel-seams", "description": "Panel seam grooves along cabin, door and nose", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "seam line"}, {"id": "nose-lip-line", "description": "Fine seam line around the nose cap", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "seam line"}, {"id": "nose-fairing-bevel", "description": "Soft chamfer where nose cap meets cabin", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_fuselage_0.add(mesh_fuselage_0);
  meshes["fuselage"] = mesh_fuselage_0;
  colliders["fuselage"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_tail_boom_1 = makeAttachmentEndpoint(null);
  const node_tail_boom_1 = new THREE.Group();
  node_tail_boom_1.name = "Tail boom__pivot";
  node_tail_boom_1.scale.set(1, 1, 1);
  if (endpoint_tail_boom_1) {
    node_tail_boom_1.position.copy(endpoint_tail_boom_1.start);
    node_tail_boom_1.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_tail_boom_1.position.set(0.0, 0.0, 0.0);
    node_tail_boom_1.rotation.set(0.0, 0.0, 0.0);
  }
  node_tail_boom_1.userData.sculptComponent = {"id": "tail-boom", "name": "Tail boom", "level": "macro", "role": "boom", "importance": 0.8, "confidence": 0.7, "primitive": "tapered-sweep", "topologyClass": "continuous-sculpt", "topologyRationale": "Rigid vehicle part; continuous lofted skin.", "geometryDescriptor": {"topologyIntent": "tapering boom, upswept toward the fin", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry", "taperedSweep": {"stations": [{"position": [-3.089, 1.875, 0.0], "rx": 0.8, "rz": 0.975}, {"position": [-3.683, 1.875, 0.0], "rx": 0.717, "rz": 0.942}, {"position": [-4.277, 1.875, 0.0], "rx": 0.55, "rz": 0.875}, {"position": [-5.168, 1.95, 0.0], "rx": 0.422, "rz": 0.725}, {"position": [-6.059, 2.029, 0.0], "rx": 0.316, "rz": 0.589}, {"position": [-6.95, 2.11, 0.0], "rx": 0.22, "rz": 0.46}, {"position": [-7.989, 2.23, 0.0], "rx": 0.17, "rz": 0.34}], "radialSegments": 20}}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-4.0, 2.1, 0], "localEnd": [-4.2, 2.1, 0], "contactType": "overlap", "embedDepth": 0.15, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 5.2, "height": 1.0, "depth": 0.9, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "boom-top-seam", "description": "Upper seam line along boom", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "seam line"}], "evidenceRefs": ["fq"]};
  node_tail_boom_1.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_tail_boom_1);
  nodes["tail-boom"] = node_tail_boom_1;
  const mesh_tail_boom_1Geometry = endpoint_tail_boom_1
    ? new THREE.CylinderGeometry(endpoint_tail_boom_1.endRadius, endpoint_tail_boom_1.baseRadius, endpoint_tail_boom_1.length, 32, 12)
    : buildTaperedSweepGeometry({"stations": [{"position": [-3.089, 1.875, 0.0], "rx": 0.8, "rz": 0.975}, {"position": [-3.683, 1.875, 0.0], "rx": 0.717, "rz": 0.942}, {"position": [-4.277, 1.875, 0.0], "rx": 0.55, "rz": 0.875}, {"position": [-5.168, 1.95, 0.0], "rx": 0.422, "rz": 0.725}, {"position": [-6.059, 2.029, 0.0], "rx": 0.316, "rz": 0.589}, {"position": [-6.95, 2.11, 0.0], "rx": 0.22, "rz": 0.46}, {"position": [-7.989, 2.23, 0.0], "rx": 0.17, "rz": 0.34}], "radialSegments": 20});
  if (!endpoint_tail_boom_1) {
    mesh_tail_boom_1Geometry.scale(1.0, 1.0, 1.0);
  }
  const mesh_tail_boom_1 = new THREE.Mesh(
    mesh_tail_boom_1Geometry,
    materialMap["hullPaint"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_tail_boom_1.name = "Tail boom";
  if (endpoint_tail_boom_1) {
    mesh_tail_boom_1.position.copy(endpoint_tail_boom_1.midpoint);
    mesh_tail_boom_1.quaternion.copy(endpoint_tail_boom_1.quaternion);
  }
  mesh_tail_boom_1.castShadow = options.castShadow ?? true;
  mesh_tail_boom_1.receiveShadow = options.receiveShadow ?? true;
  mesh_tail_boom_1.userData.sculptComponent = {"id": "tail-boom", "name": "Tail boom", "level": "macro", "role": "boom", "importance": 0.8, "confidence": 0.7, "primitive": "tapered-sweep", "topologyClass": "continuous-sculpt", "topologyRationale": "Rigid vehicle part; continuous lofted skin.", "geometryDescriptor": {"topologyIntent": "tapering boom, upswept toward the fin", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry", "taperedSweep": {"stations": [{"position": [-3.089, 1.875, 0.0], "rx": 0.8, "rz": 0.975}, {"position": [-3.683, 1.875, 0.0], "rx": 0.717, "rz": 0.942}, {"position": [-4.277, 1.875, 0.0], "rx": 0.55, "rz": 0.875}, {"position": [-5.168, 1.95, 0.0], "rx": 0.422, "rz": 0.725}, {"position": [-6.059, 2.029, 0.0], "rx": 0.316, "rz": 0.589}, {"position": [-6.95, 2.11, 0.0], "rx": 0.22, "rz": 0.46}, {"position": [-7.989, 2.23, 0.0], "rx": 0.17, "rz": 0.34}], "radialSegments": 20}}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-4.0, 2.1, 0], "localEnd": [-4.2, 2.1, 0], "contactType": "overlap", "embedDepth": 0.15, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 5.2, "height": 1.0, "depth": 0.9, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "boom-top-seam", "description": "Upper seam line along boom", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "seam line"}], "evidenceRefs": ["fq"]};
  node_tail_boom_1.add(mesh_tail_boom_1);
  meshes["tail-boom"] = mesh_tail_boom_1;
  colliders["tail-boom"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_engine_cowl_2 = makeAttachmentEndpoint(null);
  const node_engine_cowl_2 = new THREE.Group();
  node_engine_cowl_2.name = "Engine cowl hump__pivot";
  node_engine_cowl_2.scale.set(1, 1, 1);
  if (endpoint_engine_cowl_2) {
    node_engine_cowl_2.position.copy(endpoint_engine_cowl_2.start);
    node_engine_cowl_2.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_engine_cowl_2.position.set(0.0, 0.0, 0.0);
    node_engine_cowl_2.rotation.set(0.0, 0.0, 0.0);
  }
  node_engine_cowl_2.userData.sculptComponent = {"id": "engine-cowl", "name": "Engine cowl hump", "level": "macro", "role": "cowl", "importance": 0.9, "confidence": 0.7, "primitive": "tapered-sweep", "topologyClass": "continuous-sculpt", "topologyRationale": "Rigid vehicle part; continuous lofted skin.", "geometryDescriptor": {"topologyIntent": "raised hump over cabin carrying the two engines and mast", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry", "taperedSweep": {"stations": [{"position": [0.5, 2.85, 0.0], "rx": 0.3, "rz": 0.15}, {"position": [0.1, 3.075, 0.0], "rx": 0.62, "rz": 0.375}, {"position": [-0.8, 3.26, 0.0], "rx": 0.9, "rz": 0.56}, {"position": [-2.0, 3.285, 0.0], "rx": 0.95, "rz": 0.585}, {"position": [-3.0, 3.2, 0.0], "rx": 0.85, "rz": 0.5}, {"position": [-3.9, 3.0, 0.0], "rx": 0.5, "rz": 0.3}, {"position": [-4.3, 2.9, 0.0], "rx": 0.2, "rz": 0.2}], "radialSegments": 24}}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [0.5, 2.9, 0], "localEnd": [-4.3, 2.9, 0], "contactType": "overlap", "embedDepth": 0.08, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 4.8, "height": 1.1, "depth": 1.9, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "cowl-access-panels", "description": "Rectangular access panels with rivet rows on cowl", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_engine_cowl_2.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_engine_cowl_2);
  nodes["engine-cowl"] = node_engine_cowl_2;
  const mesh_engine_cowl_2Geometry = endpoint_engine_cowl_2
    ? new THREE.CylinderGeometry(endpoint_engine_cowl_2.endRadius, endpoint_engine_cowl_2.baseRadius, endpoint_engine_cowl_2.length, 32, 12)
    : buildTaperedSweepGeometry({"stations": [{"position": [0.5, 2.85, 0.0], "rx": 0.3, "rz": 0.15}, {"position": [0.1, 3.075, 0.0], "rx": 0.62, "rz": 0.375}, {"position": [-0.8, 3.26, 0.0], "rx": 0.9, "rz": 0.56}, {"position": [-2.0, 3.285, 0.0], "rx": 0.95, "rz": 0.585}, {"position": [-3.0, 3.2, 0.0], "rx": 0.85, "rz": 0.5}, {"position": [-3.9, 3.0, 0.0], "rx": 0.5, "rz": 0.3}, {"position": [-4.3, 2.9, 0.0], "rx": 0.2, "rz": 0.2}], "radialSegments": 24});
  if (!endpoint_engine_cowl_2) {
    mesh_engine_cowl_2Geometry.scale(1.0, 1.0, 1.0);
  }
  const mesh_engine_cowl_2 = new THREE.Mesh(
    mesh_engine_cowl_2Geometry,
    materialMap["hullPaint"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_engine_cowl_2.name = "Engine cowl hump";
  if (endpoint_engine_cowl_2) {
    mesh_engine_cowl_2.position.copy(endpoint_engine_cowl_2.midpoint);
    mesh_engine_cowl_2.quaternion.copy(endpoint_engine_cowl_2.quaternion);
  }
  mesh_engine_cowl_2.castShadow = options.castShadow ?? true;
  mesh_engine_cowl_2.receiveShadow = options.receiveShadow ?? true;
  mesh_engine_cowl_2.userData.sculptComponent = {"id": "engine-cowl", "name": "Engine cowl hump", "level": "macro", "role": "cowl", "importance": 0.9, "confidence": 0.7, "primitive": "tapered-sweep", "topologyClass": "continuous-sculpt", "topologyRationale": "Rigid vehicle part; continuous lofted skin.", "geometryDescriptor": {"topologyIntent": "raised hump over cabin carrying the two engines and mast", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry", "taperedSweep": {"stations": [{"position": [0.5, 2.85, 0.0], "rx": 0.3, "rz": 0.15}, {"position": [0.1, 3.075, 0.0], "rx": 0.62, "rz": 0.375}, {"position": [-0.8, 3.26, 0.0], "rx": 0.9, "rz": 0.56}, {"position": [-2.0, 3.285, 0.0], "rx": 0.95, "rz": 0.585}, {"position": [-3.0, 3.2, 0.0], "rx": 0.85, "rz": 0.5}, {"position": [-3.9, 3.0, 0.0], "rx": 0.5, "rz": 0.3}, {"position": [-4.3, 2.9, 0.0], "rx": 0.2, "rz": 0.2}], "radialSegments": 24}}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [0.5, 2.9, 0], "localEnd": [-4.3, 2.9, 0], "contactType": "overlap", "embedDepth": 0.08, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 4.8, "height": 1.1, "depth": 1.9, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "cowl-access-panels", "description": "Rectangular access panels with rivet rows on cowl", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_engine_cowl_2.add(mesh_engine_cowl_2);
  meshes["engine-cowl"] = mesh_engine_cowl_2;
  colliders["engine-cowl"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const attachment_rotor_head_3 = {"parentId": "engine-cowl", "parentSocket": "engine-cowl-socket", "localStart": [0, 3.85, 0], "localEnd": [0, 4.5, 0], "contactType": "socket", "embedDepth": 0.05, "gapTolerance": 0.01, "evidenceRefs": ["fq"]};
  const endpoint_rotor_head_3 = makeAttachmentEndpoint(attachment_rotor_head_3);
  const node_rotor_head_3 = new THREE.Group();
  node_rotor_head_3.name = "Main rotor head + mast__pivot";
  node_rotor_head_3.scale.set(1, 1, 1);
  if (endpoint_rotor_head_3) {
    node_rotor_head_3.position.copy(endpoint_rotor_head_3.start);
    node_rotor_head_3.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_rotor_head_3.position.set(0.0, 4.2, 0.0);
    node_rotor_head_3.rotation.set(0.0, 0.0, 0.0);
  }
  node_rotor_head_3.userData.sculptComponent = {"id": "rotor-head", "name": "Main rotor head + mast", "level": "macro", "role": "rotor-hub", "importance": 0.85, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "mast cylinder + hub disc with 5 sleeves", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "engine-cowl", "attachment": {"parentId": "engine-cowl", "parentSocket": "engine-cowl-socket", "localStart": [0, 3.85, 0], "localEnd": [0, 4.5, 0], "contactType": "socket", "embedDepth": 0.05, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.9, "height": 1.0, "depth": 0.9, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 4.2, 0], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "rotor-pivot", "pivot": {"mode": "explicit", "localPosition": [0, 0.3, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "swashplate", "description": "Stacked rotating/fixed swashplate rings with pitch links", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_rotor_head_3.userData.actionProfile = {"animationRole": "rotor-pivot", "pivot": {"mode": "explicit", "localPosition": [0, 0.3, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["engine-cowl"] ?? root).add(node_rotor_head_3);
  nodes["rotor-head"] = node_rotor_head_3;
  const mesh_rotor_head_3Geometry = endpoint_rotor_head_3
    ? new THREE.CylinderGeometry(endpoint_rotor_head_3.endRadius, endpoint_rotor_head_3.baseRadius, endpoint_rotor_head_3.length, 32, 12)
    : new THREE.CylinderGeometry(0.5, 0.5, 1, 48, 16);
  if (!endpoint_rotor_head_3) {
    mesh_rotor_head_3Geometry.scale(0.9, 1.0, 0.9);
  }
  const mesh_rotor_head_3 = new THREE.Mesh(
    mesh_rotor_head_3Geometry,
    materialMap["bareMetal"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_rotor_head_3.name = "Main rotor head + mast";
  if (endpoint_rotor_head_3) {
    mesh_rotor_head_3.position.copy(endpoint_rotor_head_3.midpoint);
    mesh_rotor_head_3.quaternion.copy(endpoint_rotor_head_3.quaternion);
  }
  mesh_rotor_head_3.castShadow = options.castShadow ?? true;
  mesh_rotor_head_3.receiveShadow = options.receiveShadow ?? true;
  mesh_rotor_head_3.userData.sculptComponent = {"id": "rotor-head", "name": "Main rotor head + mast", "level": "macro", "role": "rotor-hub", "importance": 0.85, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "mast cylinder + hub disc with 5 sleeves", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "engine-cowl", "attachment": {"parentId": "engine-cowl", "parentSocket": "engine-cowl-socket", "localStart": [0, 3.85, 0], "localEnd": [0, 4.5, 0], "contactType": "socket", "embedDepth": 0.05, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.9, "height": 1.0, "depth": 0.9, "units": "m", "confidence": 0.7}, "transform": {"position": [0, 4.2, 0], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "rotor-pivot", "pivot": {"mode": "explicit", "localPosition": [0, 0.3, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "swashplate", "description": "Stacked rotating/fixed swashplate rings with pitch links", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_rotor_head_3.add(mesh_rotor_head_3);
  meshes["rotor-head"] = mesh_rotor_head_3;
  colliders["rotor-head"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_tail_fin_4 = makeAttachmentEndpoint(null);
  const node_tail_fin_4 = new THREE.Group();
  node_tail_fin_4.name = "Swept tail fin__pivot";
  node_tail_fin_4.scale.set(1, 1, 1);
  if (endpoint_tail_fin_4) {
    node_tail_fin_4.position.copy(endpoint_tail_fin_4.start);
    node_tail_fin_4.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_tail_fin_4.position.set(-8.6, 3.4, 0.0);
    node_tail_fin_4.rotation.set(0.0, 0.0, 0.0);
  }
  node_tail_fin_4.userData.sculptComponent = {"id": "tail-fin", "name": "Swept tail fin", "level": "macro", "role": "fin", "importance": 0.8, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "thin swept fin, leading edge sweeps back ~55 deg, orange stripe along trailing edge", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [{"type": "taper", "axis": "y", "factor": 0.5, "notes": "fin chord narrows toward the tip; sweep via rotation"}], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-boom", "attachment": {"parentId": "tail-boom", "parentSocket": "tail-boom-socket", "localStart": [-7.6, 2.55, 0], "localEnd": [-8.6, 2.55, 0], "contactType": "butt", "embedDepth": 0.04, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 2.5, "height": 2.3, "depth": 0.14, "units": "m", "confidence": 0.7}, "transform": {"position": [-8.6, 3.4, 0], "rotation": [0, 0, 0]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "fin-orange-stripe", "description": "Orange diagonal stripe on the fin", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_tail_fin_4.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["tail-boom"] ?? root).add(node_tail_fin_4);
  nodes["tail-fin"] = node_tail_fin_4;
  const mesh_tail_fin_4Geometry = endpoint_tail_fin_4
    ? new THREE.CylinderGeometry(endpoint_tail_fin_4.endRadius, endpoint_tail_fin_4.baseRadius, endpoint_tail_fin_4.length, 32, 12)
    : new THREE.BoxGeometry(1, 1, 1, 12, 12, 12);
  if (!endpoint_tail_fin_4) {
    mesh_tail_fin_4Geometry.scale(2.5, 2.3, 0.14);
  }
  const mesh_tail_fin_4 = new THREE.Mesh(
    mesh_tail_fin_4Geometry,
    materialMap["hullPaint"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_tail_fin_4.name = "Swept tail fin";
  if (endpoint_tail_fin_4) {
    mesh_tail_fin_4.position.copy(endpoint_tail_fin_4.midpoint);
    mesh_tail_fin_4.quaternion.copy(endpoint_tail_fin_4.quaternion);
  }
  mesh_tail_fin_4.castShadow = options.castShadow ?? true;
  mesh_tail_fin_4.receiveShadow = options.receiveShadow ?? true;
  mesh_tail_fin_4.userData.sculptComponent = {"id": "tail-fin", "name": "Swept tail fin", "level": "macro", "role": "fin", "importance": 0.8, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "thin swept fin, leading edge sweeps back ~55 deg, orange stripe along trailing edge", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [{"type": "taper", "axis": "y", "factor": 0.5, "notes": "fin chord narrows toward the tip; sweep via rotation"}], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-boom", "attachment": {"parentId": "tail-boom", "parentSocket": "tail-boom-socket", "localStart": [-7.6, 2.55, 0], "localEnd": [-8.6, 2.55, 0], "contactType": "butt", "embedDepth": 0.04, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 2.5, "height": 2.3, "depth": 0.14, "units": "m", "confidence": 0.7}, "transform": {"position": [-8.6, 3.4, 0], "rotation": [0, 0, 0]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "fin-orange-stripe", "description": "Orange diagonal stripe on the fin", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_tail_fin_4.add(mesh_tail_fin_4);
  meshes["tail-fin"] = mesh_tail_fin_4;
  colliders["tail-fin"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_rescue_hoist_5 = makeAttachmentEndpoint(null);
  const node_rescue_hoist_5 = new THREE.Group();
  node_rescue_hoist_5.name = "Rescue hoist assembly__pivot";
  node_rescue_hoist_5.scale.set(1, 1, 1);
  if (endpoint_rescue_hoist_5) {
    node_rescue_hoist_5.position.copy(endpoint_rescue_hoist_5.start);
    node_rescue_hoist_5.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_rescue_hoist_5.position.set(1.6, 3.25, -1.1);
    node_rescue_hoist_5.rotation.set(0.0, 0.0, 0.0);
  }
  node_rescue_hoist_5.userData.sculptComponent = {"id": "rescue-hoist", "name": "Rescue hoist assembly", "level": "macro", "role": "hoist", "importance": 0.8, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "truss boom on a roof base above starboard door, cable and hook", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [1.5, 2.9, -1.0], "localEnd": [1.4, 3.1, -1.1], "contactType": "bolted", "embedDepth": 0.03, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 1.9, "height": 1.1, "depth": 0.35, "units": "m", "confidence": 0.7}, "transform": {"position": [1.6, 3.25, -1.1], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "boom-swing", "pivot": {"mode": "explicit", "localPosition": [0.9, -0.4, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "hoist-truss", "description": "Open truss boom with two parallel tubes and cross members", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_rescue_hoist_5.userData.actionProfile = {"animationRole": "boom-swing", "pivot": {"mode": "explicit", "localPosition": [0.9, -0.4, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_rescue_hoist_5);
  nodes["rescue-hoist"] = node_rescue_hoist_5;
  const mesh_rescue_hoist_5Geometry = endpoint_rescue_hoist_5
    ? new THREE.CylinderGeometry(endpoint_rescue_hoist_5.endRadius, endpoint_rescue_hoist_5.baseRadius, endpoint_rescue_hoist_5.length, 32, 12)
    : new THREE.BoxGeometry(1, 1, 1, 12, 12, 12);
  if (!endpoint_rescue_hoist_5) {
    mesh_rescue_hoist_5Geometry.scale(1.9, 1.1, 0.35);
  }
  const mesh_rescue_hoist_5 = new THREE.Mesh(
    mesh_rescue_hoist_5Geometry,
    materialMap["bareMetal"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_rescue_hoist_5.name = "Rescue hoist assembly";
  if (endpoint_rescue_hoist_5) {
    mesh_rescue_hoist_5.position.copy(endpoint_rescue_hoist_5.midpoint);
    mesh_rescue_hoist_5.quaternion.copy(endpoint_rescue_hoist_5.quaternion);
  }
  mesh_rescue_hoist_5.castShadow = options.castShadow ?? true;
  mesh_rescue_hoist_5.receiveShadow = options.receiveShadow ?? true;
  mesh_rescue_hoist_5.userData.sculptComponent = {"id": "rescue-hoist", "name": "Rescue hoist assembly", "level": "macro", "role": "hoist", "importance": 0.8, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "truss boom on a roof base above starboard door, cable and hook", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [1.5, 2.9, -1.0], "localEnd": [1.4, 3.1, -1.1], "contactType": "bolted", "embedDepth": 0.03, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 1.9, "height": 1.1, "depth": 0.35, "units": "m", "confidence": 0.7}, "transform": {"position": [1.6, 3.25, -1.1], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "boom-swing", "pivot": {"mode": "explicit", "localPosition": [0.9, -0.4, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "hoist-truss", "description": "Open truss boom with two parallel tubes and cross members", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_rescue_hoist_5.add(mesh_rescue_hoist_5);
  meshes["rescue-hoist"] = mesh_rescue_hoist_5;
  colliders["rescue-hoist"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_rack_star_6 = makeAttachmentEndpoint(null);
  const node_rack_star_6 = new THREE.Group();
  node_rack_star_6.name = "Starboard equipment rack__pivot";
  node_rack_star_6.scale.set(1, 1, 1);
  if (endpoint_rack_star_6) {
    node_rack_star_6.position.copy(endpoint_rack_star_6.start);
    node_rack_star_6.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_rack_star_6.position.set(-1.5, 1.55, -1.75);
    node_rack_star_6.rotation.set(0.0, 0.0, 0.0);
  }
  node_rack_star_6.userData.sculptComponent = {"id": "rack-star", "name": "Starboard equipment rack", "level": "macro", "role": "rack", "importance": 0.7, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Starboard equipment rack (rack)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 1.55, -1.75], "localEnd": [-1.5, 1.55, -1.75], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 1.9, "height": 0.9, "depth": 0.6, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 1.55, -1.75], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "rack-containers", "description": "Two grey lidded cases with latch bars on a tube frame", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_rack_star_6.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_rack_star_6);
  nodes["rack-star"] = node_rack_star_6;
  const mesh_rack_star_6Geometry = endpoint_rack_star_6
    ? new THREE.CylinderGeometry(endpoint_rack_star_6.endRadius, endpoint_rack_star_6.baseRadius, endpoint_rack_star_6.length, 32, 12)
    : new THREE.BoxGeometry(1, 1, 1, 12, 12, 12);
  if (!endpoint_rack_star_6) {
    mesh_rack_star_6Geometry.scale(1.9, 0.9, 0.6);
  }
  const mesh_rack_star_6 = new THREE.Mesh(
    mesh_rack_star_6Geometry,
    materialMap["bareMetal"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_rack_star_6.name = "Starboard equipment rack";
  if (endpoint_rack_star_6) {
    mesh_rack_star_6.position.copy(endpoint_rack_star_6.midpoint);
    mesh_rack_star_6.quaternion.copy(endpoint_rack_star_6.quaternion);
  }
  mesh_rack_star_6.castShadow = options.castShadow ?? true;
  mesh_rack_star_6.receiveShadow = options.receiveShadow ?? true;
  mesh_rack_star_6.userData.sculptComponent = {"id": "rack-star", "name": "Starboard equipment rack", "level": "macro", "role": "rack", "importance": 0.7, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Starboard equipment rack (rack)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 1.55, -1.75], "localEnd": [-1.5, 1.55, -1.75], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 1.9, "height": 0.9, "depth": 0.6, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 1.55, -1.75], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [{"id": "rack-containers", "description": "Two grey lidded cases with latch bars on a tube frame", "confidence": 0.7, "level": "meso", "evidence": ["fq"], "placement": "see component", "size": "small", "orientation": "surface-aligned", "materialEffect": "value/roughness change", "geometryEffect": "relief or inset", "type": "raised ridge"}], "evidenceRefs": ["fq"]};
  node_rack_star_6.add(mesh_rack_star_6);
  meshes["rack-star"] = mesh_rack_star_6;
  colliders["rack-star"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_rack_port_7 = makeAttachmentEndpoint(null);
  const node_rack_port_7 = new THREE.Group();
  node_rack_port_7.name = "Port equipment rack__pivot";
  node_rack_port_7.scale.set(1, 1, 1);
  if (endpoint_rack_port_7) {
    node_rack_port_7.position.copy(endpoint_rack_port_7.start);
    node_rack_port_7.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_rack_port_7.position.set(-1.5, 1.55, 1.75);
    node_rack_port_7.rotation.set(0.0, 0.0, 0.0);
  }
  node_rack_port_7.userData.sculptComponent = {"id": "rack-port", "name": "Port equipment rack", "level": "macro", "role": "rack", "importance": 0.5, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Port equipment rack (rack)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 1.55, 1.75], "localEnd": [-1.5, 1.55, 1.75], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 1.9, "height": 0.9, "depth": 0.6, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 1.55, 1.75], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_rack_port_7.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_rack_port_7);
  nodes["rack-port"] = node_rack_port_7;
  const mesh_rack_port_7Geometry = endpoint_rack_port_7
    ? new THREE.CylinderGeometry(endpoint_rack_port_7.endRadius, endpoint_rack_port_7.baseRadius, endpoint_rack_port_7.length, 32, 12)
    : new THREE.BoxGeometry(1, 1, 1, 12, 12, 12);
  if (!endpoint_rack_port_7) {
    mesh_rack_port_7Geometry.scale(1.9, 0.9, 0.6);
  }
  const mesh_rack_port_7 = new THREE.Mesh(
    mesh_rack_port_7Geometry,
    materialMap["bareMetal"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_rack_port_7.name = "Port equipment rack";
  if (endpoint_rack_port_7) {
    mesh_rack_port_7.position.copy(endpoint_rack_port_7.midpoint);
    mesh_rack_port_7.quaternion.copy(endpoint_rack_port_7.quaternion);
  }
  mesh_rack_port_7.castShadow = options.castShadow ?? true;
  mesh_rack_port_7.receiveShadow = options.receiveShadow ?? true;
  mesh_rack_port_7.userData.sculptComponent = {"id": "rack-port", "name": "Port equipment rack", "level": "macro", "role": "rack", "importance": 0.5, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Port equipment rack (rack)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 1.55, 1.75], "localEnd": [-1.5, 1.55, 1.75], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 1.9, "height": 0.9, "depth": 0.6, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 1.55, 1.75], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_rack_port_7.add(mesh_rack_port_7);
  meshes["rack-port"] = mesh_rack_port_7;
  colliders["rack-port"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const attachment_main_gear_strut_s_8 = {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.9, -1.55], "localEnd": [-1.5, 0.9, -1.55], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]};
  const endpoint_main_gear_strut_s_8 = makeAttachmentEndpoint(attachment_main_gear_strut_s_8);
  const node_main_gear_strut_s_8 = new THREE.Group();
  node_main_gear_strut_s_8.name = "Main gear strut starboard__pivot";
  node_main_gear_strut_s_8.scale.set(1, 1, 1);
  if (endpoint_main_gear_strut_s_8) {
    node_main_gear_strut_s_8.position.copy(endpoint_main_gear_strut_s_8.start);
    node_main_gear_strut_s_8.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_main_gear_strut_s_8.position.set(-1.5, 0.9, -1.55);
    node_main_gear_strut_s_8.rotation.set(0.0, 0.0, 0.0);
  }
  node_main_gear_strut_s_8.userData.sculptComponent = {"id": "main-gear-strut-s", "name": "Main gear strut starboard", "level": "macro", "role": "gear", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main gear strut starboard (gear)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.9, -1.55], "localEnd": [-1.5, 0.9, -1.55], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.12, "height": 1.2, "depth": 0.12, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.9, -1.55], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_gear_strut_s_8.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_main_gear_strut_s_8);
  nodes["main-gear-strut-s"] = node_main_gear_strut_s_8;
  const mesh_main_gear_strut_s_8Geometry = endpoint_main_gear_strut_s_8
    ? new THREE.CylinderGeometry(endpoint_main_gear_strut_s_8.endRadius, endpoint_main_gear_strut_s_8.baseRadius, endpoint_main_gear_strut_s_8.length, 32, 12)
    : new THREE.CylinderGeometry(0.5, 0.5, 1, 48, 16);
  if (!endpoint_main_gear_strut_s_8) {
    mesh_main_gear_strut_s_8Geometry.scale(0.12, 1.2, 0.12);
  }
  const mesh_main_gear_strut_s_8 = new THREE.Mesh(
    mesh_main_gear_strut_s_8Geometry,
    materialMap["bareMetal"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_main_gear_strut_s_8.name = "Main gear strut starboard";
  if (endpoint_main_gear_strut_s_8) {
    mesh_main_gear_strut_s_8.position.copy(endpoint_main_gear_strut_s_8.midpoint);
    mesh_main_gear_strut_s_8.quaternion.copy(endpoint_main_gear_strut_s_8.quaternion);
  }
  mesh_main_gear_strut_s_8.castShadow = options.castShadow ?? true;
  mesh_main_gear_strut_s_8.receiveShadow = options.receiveShadow ?? true;
  mesh_main_gear_strut_s_8.userData.sculptComponent = {"id": "main-gear-strut-s", "name": "Main gear strut starboard", "level": "macro", "role": "gear", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main gear strut starboard (gear)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.9, -1.55], "localEnd": [-1.5, 0.9, -1.55], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.12, "height": 1.2, "depth": 0.12, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.9, -1.55], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_gear_strut_s_8.add(mesh_main_gear_strut_s_8);
  meshes["main-gear-strut-s"] = mesh_main_gear_strut_s_8;
  colliders["main-gear-strut-s"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const attachment_main_gear_strut_p_9 = {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.9, 1.55], "localEnd": [-1.5, 0.9, 1.55], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]};
  const endpoint_main_gear_strut_p_9 = makeAttachmentEndpoint(attachment_main_gear_strut_p_9);
  const node_main_gear_strut_p_9 = new THREE.Group();
  node_main_gear_strut_p_9.name = "Main gear strut port__pivot";
  node_main_gear_strut_p_9.scale.set(1, 1, 1);
  if (endpoint_main_gear_strut_p_9) {
    node_main_gear_strut_p_9.position.copy(endpoint_main_gear_strut_p_9.start);
    node_main_gear_strut_p_9.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_main_gear_strut_p_9.position.set(-1.5, 0.9, 1.55);
    node_main_gear_strut_p_9.rotation.set(0.0, 0.0, 0.0);
  }
  node_main_gear_strut_p_9.userData.sculptComponent = {"id": "main-gear-strut-p", "name": "Main gear strut port", "level": "macro", "role": "gear", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main gear strut port (gear)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.9, 1.55], "localEnd": [-1.5, 0.9, 1.55], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.12, "height": 1.2, "depth": 0.12, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.9, 1.55], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_gear_strut_p_9.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_main_gear_strut_p_9);
  nodes["main-gear-strut-p"] = node_main_gear_strut_p_9;
  const mesh_main_gear_strut_p_9Geometry = endpoint_main_gear_strut_p_9
    ? new THREE.CylinderGeometry(endpoint_main_gear_strut_p_9.endRadius, endpoint_main_gear_strut_p_9.baseRadius, endpoint_main_gear_strut_p_9.length, 32, 12)
    : new THREE.CylinderGeometry(0.5, 0.5, 1, 48, 16);
  if (!endpoint_main_gear_strut_p_9) {
    mesh_main_gear_strut_p_9Geometry.scale(0.12, 1.2, 0.12);
  }
  const mesh_main_gear_strut_p_9 = new THREE.Mesh(
    mesh_main_gear_strut_p_9Geometry,
    materialMap["bareMetal"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_main_gear_strut_p_9.name = "Main gear strut port";
  if (endpoint_main_gear_strut_p_9) {
    mesh_main_gear_strut_p_9.position.copy(endpoint_main_gear_strut_p_9.midpoint);
    mesh_main_gear_strut_p_9.quaternion.copy(endpoint_main_gear_strut_p_9.quaternion);
  }
  mesh_main_gear_strut_p_9.castShadow = options.castShadow ?? true;
  mesh_main_gear_strut_p_9.receiveShadow = options.receiveShadow ?? true;
  mesh_main_gear_strut_p_9.userData.sculptComponent = {"id": "main-gear-strut-p", "name": "Main gear strut port", "level": "macro", "role": "gear", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main gear strut port (gear)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.9, 1.55], "localEnd": [-1.5, 0.9, 1.55], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.12, "height": 1.2, "depth": 0.12, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.9, 1.55], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_gear_strut_p_9.add(mesh_main_gear_strut_p_9);
  meshes["main-gear-strut-p"] = mesh_main_gear_strut_p_9;
  colliders["main-gear-strut-p"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const attachment_main_wheel_s_10 = {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.33, -1.65], "localEnd": [-1.5, 0.33, -1.65], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]};
  const endpoint_main_wheel_s_10 = makeAttachmentEndpoint(attachment_main_wheel_s_10);
  const node_main_wheel_s_10 = new THREE.Group();
  node_main_wheel_s_10.name = "Main wheel starboard__pivot";
  node_main_wheel_s_10.scale.set(1, 1, 1);
  if (endpoint_main_wheel_s_10) {
    node_main_wheel_s_10.position.copy(endpoint_main_wheel_s_10.start);
    node_main_wheel_s_10.rotation.set(1.5707963267948966, 0.0, 0.0);
  } else {
    node_main_wheel_s_10.position.set(-1.5, 0.33, -1.65);
    node_main_wheel_s_10.rotation.set(1.5707963267948966, 0.0, 0.0);
  }
  node_main_wheel_s_10.userData.sculptComponent = {"id": "main-wheel-s", "name": "Main wheel starboard", "level": "macro", "role": "wheel", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main wheel starboard (wheel)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.33, -1.65], "localEnd": [-1.5, 0.33, -1.65], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.66, "height": 0.66, "depth": 0.3, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.33, -1.65], "rotation": [1.5707963267948966, 0, 0]}, "material": "blackRubber", "materialLayers": ["blackRubber"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(22,24,26,1.0)", "secondaryAlbedo": "rgba(40,42,44,1.0)", "materialClass": "rubber", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_wheel_s_10.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_main_wheel_s_10);
  nodes["main-wheel-s"] = node_main_wheel_s_10;
  const mesh_main_wheel_s_10Geometry = endpoint_main_wheel_s_10
    ? new THREE.CylinderGeometry(endpoint_main_wheel_s_10.endRadius, endpoint_main_wheel_s_10.baseRadius, endpoint_main_wheel_s_10.length, 32, 12)
    : new THREE.CylinderGeometry(0.5, 0.5, 1, 48, 16);
  if (!endpoint_main_wheel_s_10) {
    mesh_main_wheel_s_10Geometry.scale(0.66, 0.66, 0.3);
  }
  const mesh_main_wheel_s_10 = new THREE.Mesh(
    mesh_main_wheel_s_10Geometry,
    materialMap["blackRubber"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_main_wheel_s_10.name = "Main wheel starboard";
  if (endpoint_main_wheel_s_10) {
    mesh_main_wheel_s_10.position.copy(endpoint_main_wheel_s_10.midpoint);
    mesh_main_wheel_s_10.quaternion.copy(endpoint_main_wheel_s_10.quaternion);
  }
  mesh_main_wheel_s_10.castShadow = options.castShadow ?? true;
  mesh_main_wheel_s_10.receiveShadow = options.receiveShadow ?? true;
  mesh_main_wheel_s_10.userData.sculptComponent = {"id": "main-wheel-s", "name": "Main wheel starboard", "level": "macro", "role": "wheel", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main wheel starboard (wheel)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.33, -1.65], "localEnd": [-1.5, 0.33, -1.65], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.66, "height": 0.66, "depth": 0.3, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.33, -1.65], "rotation": [1.5707963267948966, 0, 0]}, "material": "blackRubber", "materialLayers": ["blackRubber"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(22,24,26,1.0)", "secondaryAlbedo": "rgba(40,42,44,1.0)", "materialClass": "rubber", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_wheel_s_10.add(mesh_main_wheel_s_10);
  meshes["main-wheel-s"] = mesh_main_wheel_s_10;
  colliders["main-wheel-s"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const attachment_main_wheel_p_11 = {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.33, 1.65], "localEnd": [-1.5, 0.33, 1.65], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]};
  const endpoint_main_wheel_p_11 = makeAttachmentEndpoint(attachment_main_wheel_p_11);
  const node_main_wheel_p_11 = new THREE.Group();
  node_main_wheel_p_11.name = "Main wheel port__pivot";
  node_main_wheel_p_11.scale.set(1, 1, 1);
  if (endpoint_main_wheel_p_11) {
    node_main_wheel_p_11.position.copy(endpoint_main_wheel_p_11.start);
    node_main_wheel_p_11.rotation.set(1.5707963267948966, 0.0, 0.0);
  } else {
    node_main_wheel_p_11.position.set(-1.5, 0.33, 1.65);
    node_main_wheel_p_11.rotation.set(1.5707963267948966, 0.0, 0.0);
  }
  node_main_wheel_p_11.userData.sculptComponent = {"id": "main-wheel-p", "name": "Main wheel port", "level": "macro", "role": "wheel", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main wheel port (wheel)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.33, 1.65], "localEnd": [-1.5, 0.33, 1.65], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.66, "height": 0.66, "depth": 0.3, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.33, 1.65], "rotation": [1.5707963267948966, 0, 0]}, "material": "blackRubber", "materialLayers": ["blackRubber"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(22,24,26,1.0)", "secondaryAlbedo": "rgba(40,42,44,1.0)", "materialClass": "rubber", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_wheel_p_11.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_main_wheel_p_11);
  nodes["main-wheel-p"] = node_main_wheel_p_11;
  const mesh_main_wheel_p_11Geometry = endpoint_main_wheel_p_11
    ? new THREE.CylinderGeometry(endpoint_main_wheel_p_11.endRadius, endpoint_main_wheel_p_11.baseRadius, endpoint_main_wheel_p_11.length, 32, 12)
    : new THREE.CylinderGeometry(0.5, 0.5, 1, 48, 16);
  if (!endpoint_main_wheel_p_11) {
    mesh_main_wheel_p_11Geometry.scale(0.66, 0.66, 0.3);
  }
  const mesh_main_wheel_p_11 = new THREE.Mesh(
    mesh_main_wheel_p_11Geometry,
    materialMap["blackRubber"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_main_wheel_p_11.name = "Main wheel port";
  if (endpoint_main_wheel_p_11) {
    mesh_main_wheel_p_11.position.copy(endpoint_main_wheel_p_11.midpoint);
    mesh_main_wheel_p_11.quaternion.copy(endpoint_main_wheel_p_11.quaternion);
  }
  mesh_main_wheel_p_11.castShadow = options.castShadow ?? true;
  mesh_main_wheel_p_11.receiveShadow = options.receiveShadow ?? true;
  mesh_main_wheel_p_11.userData.sculptComponent = {"id": "main-wheel-p", "name": "Main wheel port", "level": "macro", "role": "wheel", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main wheel port (wheel)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [-1.5, 0.33, 1.65], "localEnd": [-1.5, 0.33, 1.65], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.66, "height": 0.66, "depth": 0.3, "units": "m", "confidence": 0.7}, "transform": {"position": [-1.5, 0.33, 1.65], "rotation": [1.5707963267948966, 0, 0]}, "material": "blackRubber", "materialLayers": ["blackRubber"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(22,24,26,1.0)", "secondaryAlbedo": "rgba(40,42,44,1.0)", "materialClass": "rubber", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_wheel_p_11.add(mesh_main_wheel_p_11);
  meshes["main-wheel-p"] = mesh_main_wheel_p_11;
  colliders["main-wheel-p"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const attachment_nose_wheels_12 = {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [3.6, 0.3, 0], "localEnd": [3.6, 0.3, 0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]};
  const endpoint_nose_wheels_12 = makeAttachmentEndpoint(attachment_nose_wheels_12);
  const node_nose_wheels_12 = new THREE.Group();
  node_nose_wheels_12.name = "Nose twin wheels__pivot";
  node_nose_wheels_12.scale.set(1, 1, 1);
  if (endpoint_nose_wheels_12) {
    node_nose_wheels_12.position.copy(endpoint_nose_wheels_12.start);
    node_nose_wheels_12.rotation.set(1.5707963267948966, 0.0, 0.0);
  } else {
    node_nose_wheels_12.position.set(3.6, 0.3, 0.0);
    node_nose_wheels_12.rotation.set(1.5707963267948966, 0.0, 0.0);
  }
  node_nose_wheels_12.userData.sculptComponent = {"id": "nose-wheels", "name": "Nose twin wheels", "level": "macro", "role": "wheel", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Nose twin wheels (wheel)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [3.6, 0.3, 0], "localEnd": [3.6, 0.3, 0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.6, "height": 0.6, "depth": 0.7, "units": "m", "confidence": 0.7}, "transform": {"position": [3.6, 0.3, 0], "rotation": [1.5707963267948966, 0, 0]}, "material": "blackRubber", "materialLayers": ["blackRubber"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(22,24,26,1.0)", "secondaryAlbedo": "rgba(40,42,44,1.0)", "materialClass": "rubber", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_nose_wheels_12.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["fuselage"] ?? root).add(node_nose_wheels_12);
  nodes["nose-wheels"] = node_nose_wheels_12;
  const mesh_nose_wheels_12Geometry = endpoint_nose_wheels_12
    ? new THREE.CylinderGeometry(endpoint_nose_wheels_12.endRadius, endpoint_nose_wheels_12.baseRadius, endpoint_nose_wheels_12.length, 32, 12)
    : new THREE.CylinderGeometry(0.5, 0.5, 1, 48, 16);
  if (!endpoint_nose_wheels_12) {
    mesh_nose_wheels_12Geometry.scale(0.6, 0.6, 0.7);
  }
  const mesh_nose_wheels_12 = new THREE.Mesh(
    mesh_nose_wheels_12Geometry,
    materialMap["blackRubber"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_nose_wheels_12.name = "Nose twin wheels";
  if (endpoint_nose_wheels_12) {
    mesh_nose_wheels_12.position.copy(endpoint_nose_wheels_12.midpoint);
    mesh_nose_wheels_12.quaternion.copy(endpoint_nose_wheels_12.quaternion);
  }
  mesh_nose_wheels_12.castShadow = options.castShadow ?? true;
  mesh_nose_wheels_12.receiveShadow = options.receiveShadow ?? true;
  mesh_nose_wheels_12.userData.sculptComponent = {"id": "nose-wheels", "name": "Nose twin wheels", "level": "macro", "role": "wheel", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Nose twin wheels (wheel)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "fuselage", "attachment": {"parentId": "fuselage", "parentSocket": "fuselage-socket", "localStart": [3.6, 0.3, 0], "localEnd": [3.6, 0.3, 0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.6, "height": 0.6, "depth": 0.7, "units": "m", "confidence": 0.7}, "transform": {"position": [3.6, 0.3, 0], "rotation": [1.5707963267948966, 0, 0]}, "material": "blackRubber", "materialLayers": ["blackRubber"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(22,24,26,1.0)", "secondaryAlbedo": "rgba(40,42,44,1.0)", "materialClass": "rubber", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_nose_wheels_12.add(mesh_nose_wheels_12);
  meshes["nose-wheels"] = mesh_nose_wheels_12;
  colliders["nose-wheels"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_horizontal_stab_13 = makeAttachmentEndpoint(null);
  const node_horizontal_stab_13 = new THREE.Group();
  node_horizontal_stab_13.name = "Horizontal stabilizer__pivot";
  node_horizontal_stab_13.scale.set(1, 1, 1);
  if (endpoint_horizontal_stab_13) {
    node_horizontal_stab_13.position.copy(endpoint_horizontal_stab_13.start);
    node_horizontal_stab_13.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_horizontal_stab_13.position.set(-7.6, 2.5, 0.0);
    node_horizontal_stab_13.rotation.set(0.0, 0.0, 0.0);
  }
  node_horizontal_stab_13.userData.sculptComponent = {"id": "horizontal-stab", "name": "Horizontal stabilizer", "level": "macro", "role": "stab", "importance": 0.6, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Horizontal stabilizer (stab)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-boom", "attachment": {"parentId": "tail-boom", "parentSocket": "tail-boom-socket", "localStart": [-7.6, 2.5, 0], "localEnd": [-7.6, 2.5, 0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.8, "height": 0.08, "depth": 3.5, "units": "m", "confidence": 0.7}, "transform": {"position": [-7.6, 2.5, 0], "rotation": [0, 0, 0]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_horizontal_stab_13.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["tail-boom"] ?? root).add(node_horizontal_stab_13);
  nodes["horizontal-stab"] = node_horizontal_stab_13;
  const mesh_horizontal_stab_13Geometry = endpoint_horizontal_stab_13
    ? new THREE.CylinderGeometry(endpoint_horizontal_stab_13.endRadius, endpoint_horizontal_stab_13.baseRadius, endpoint_horizontal_stab_13.length, 32, 12)
    : new THREE.BoxGeometry(1, 1, 1, 12, 12, 12);
  if (!endpoint_horizontal_stab_13) {
    mesh_horizontal_stab_13Geometry.scale(0.8, 0.08, 3.5);
  }
  const mesh_horizontal_stab_13 = new THREE.Mesh(
    mesh_horizontal_stab_13Geometry,
    materialMap["hullPaint"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_horizontal_stab_13.name = "Horizontal stabilizer";
  if (endpoint_horizontal_stab_13) {
    mesh_horizontal_stab_13.position.copy(endpoint_horizontal_stab_13.midpoint);
    mesh_horizontal_stab_13.quaternion.copy(endpoint_horizontal_stab_13.quaternion);
  }
  mesh_horizontal_stab_13.castShadow = options.castShadow ?? true;
  mesh_horizontal_stab_13.receiveShadow = options.receiveShadow ?? true;
  mesh_horizontal_stab_13.userData.sculptComponent = {"id": "horizontal-stab", "name": "Horizontal stabilizer", "level": "macro", "role": "stab", "importance": 0.6, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Horizontal stabilizer (stab)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-boom", "attachment": {"parentId": "tail-boom", "parentSocket": "tail-boom-socket", "localStart": [-7.6, 2.5, 0], "localEnd": [-7.6, 2.5, 0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.8, "height": 0.08, "depth": 3.5, "units": "m", "confidence": 0.7}, "transform": {"position": [-7.6, 2.5, 0], "rotation": [0, 0, 0]}, "material": "hullPaint", "materialLayers": ["hullPaint"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(163,169,174,1.0)", "secondaryAlbedo": "rgba(142,149,155,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_horizontal_stab_13.add(mesh_horizontal_stab_13);
  meshes["horizontal-stab"] = mesh_horizontal_stab_13;
  colliders["horizontal-stab"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const attachment_tail_rotor_hub_14 = {"parentId": "tail-fin", "parentSocket": "tail-fin-socket", "localStart": [-0.1, -0.4, -0.45], "localEnd": [-0.1, -0.4, -0.45], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]};
  const endpoint_tail_rotor_hub_14 = makeAttachmentEndpoint(attachment_tail_rotor_hub_14);
  const node_tail_rotor_hub_14 = new THREE.Group();
  node_tail_rotor_hub_14.name = "Tail rotor hub__pivot";
  node_tail_rotor_hub_14.scale.set(1, 1, 1);
  if (endpoint_tail_rotor_hub_14) {
    node_tail_rotor_hub_14.position.copy(endpoint_tail_rotor_hub_14.start);
    node_tail_rotor_hub_14.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_tail_rotor_hub_14.position.set(-0.1, -0.4, -0.45);
    node_tail_rotor_hub_14.rotation.set(0.0, 0.0, 0.0);
  }
  node_tail_rotor_hub_14.userData.sculptComponent = {"id": "tail-rotor-hub", "name": "Tail rotor hub", "level": "macro", "role": "hub", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Tail rotor hub (hub)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-fin", "attachment": {"parentId": "tail-fin", "parentSocket": "tail-fin-socket", "localStart": [-0.1, -0.4, -0.45], "localEnd": [-0.1, -0.4, -0.45], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.28, "height": 0.28, "depth": 0.28, "units": "m", "confidence": 0.7}, "transform": {"position": [-0.1, -0.4, -0.45], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "rotor-pivot", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_tail_rotor_hub_14.userData.actionProfile = {"animationRole": "rotor-pivot", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["tail-fin"] ?? root).add(node_tail_rotor_hub_14);
  nodes["tail-rotor-hub"] = node_tail_rotor_hub_14;
  const mesh_tail_rotor_hub_14Geometry = endpoint_tail_rotor_hub_14
    ? new THREE.CylinderGeometry(endpoint_tail_rotor_hub_14.endRadius, endpoint_tail_rotor_hub_14.baseRadius, endpoint_tail_rotor_hub_14.length, 32, 12)
    : new THREE.CylinderGeometry(0.5, 0.5, 1, 48, 16);
  if (!endpoint_tail_rotor_hub_14) {
    mesh_tail_rotor_hub_14Geometry.scale(0.28, 0.28, 0.28);
  }
  const mesh_tail_rotor_hub_14 = new THREE.Mesh(
    mesh_tail_rotor_hub_14Geometry,
    materialMap["bareMetal"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_tail_rotor_hub_14.name = "Tail rotor hub";
  if (endpoint_tail_rotor_hub_14) {
    mesh_tail_rotor_hub_14.position.copy(endpoint_tail_rotor_hub_14.midpoint);
    mesh_tail_rotor_hub_14.quaternion.copy(endpoint_tail_rotor_hub_14.quaternion);
  }
  mesh_tail_rotor_hub_14.castShadow = options.castShadow ?? true;
  mesh_tail_rotor_hub_14.receiveShadow = options.receiveShadow ?? true;
  mesh_tail_rotor_hub_14.userData.sculptComponent = {"id": "tail-rotor-hub", "name": "Tail rotor hub", "level": "macro", "role": "hub", "importance": 0.5, "confidence": 0.7, "primitive": "cylinder", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Tail rotor hub (hub)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-fin", "attachment": {"parentId": "tail-fin", "parentSocket": "tail-fin-socket", "localStart": [-0.1, -0.4, -0.45], "localEnd": [-0.1, -0.4, -0.45], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.28, "height": 0.28, "depth": 0.28, "units": "m", "confidence": 0.7}, "transform": {"position": [-0.1, -0.4, -0.45], "rotation": [0, 0, 0]}, "material": "bareMetal", "materialLayers": ["bareMetal"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(139,144,150,1.0)", "secondaryAlbedo": "rgba(170,175,180,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "rotor-pivot", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_tail_rotor_hub_14.add(mesh_tail_rotor_hub_14);
  meshes["tail-rotor-hub"] = mesh_tail_rotor_hub_14;
  colliders["tail-rotor-hub"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_main_blade_15 = makeAttachmentEndpoint(null);
  const node_main_blade_15 = new THREE.Group();
  node_main_blade_15.name = "Main rotor blade (template)__pivot";
  node_main_blade_15.scale.set(1, 1, 1);
  if (endpoint_main_blade_15) {
    node_main_blade_15.position.copy(endpoint_main_blade_15.start);
    node_main_blade_15.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_main_blade_15.position.set(3.9, 0.3, 0.0);
    node_main_blade_15.rotation.set(0.0, 0.0, 0.0);
  }
  node_main_blade_15.userData.sculptComponent = {"id": "main-blade", "name": "Main rotor blade (template)", "level": "macro", "role": "blade", "importance": 0.8, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main rotor blade (template) (blade)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "rotor-head", "attachment": {"parentId": "rotor-head", "parentSocket": "rotor-head-socket", "localStart": [3.9, 0.3, 0], "localEnd": [3.9, 0.3, 0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 6.4, "height": 0.05, "depth": 0.5, "units": "m", "confidence": 0.7}, "transform": {"position": [3.9, 0.3, 0], "rotation": [0, 0, 0]}, "material": "bladeGrey", "materialLayers": ["bladeGrey"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(108,114,120,1.0)", "secondaryAlbedo": "rgba(90,96,102,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_blade_15.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["rotor-head"] ?? root).add(node_main_blade_15);
  nodes["main-blade"] = node_main_blade_15;
  const mesh_main_blade_15Geometry = endpoint_main_blade_15
    ? new THREE.CylinderGeometry(endpoint_main_blade_15.endRadius, endpoint_main_blade_15.baseRadius, endpoint_main_blade_15.length, 32, 12)
    : new THREE.BoxGeometry(1, 1, 1, 12, 12, 12);
  if (!endpoint_main_blade_15) {
    mesh_main_blade_15Geometry.scale(6.4, 0.05, 0.5);
  }
  const mesh_main_blade_15 = new THREE.Mesh(
    mesh_main_blade_15Geometry,
    materialMap["bladeGrey"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_main_blade_15.name = "Main rotor blade (template)";
  if (endpoint_main_blade_15) {
    mesh_main_blade_15.position.copy(endpoint_main_blade_15.midpoint);
    mesh_main_blade_15.quaternion.copy(endpoint_main_blade_15.quaternion);
  }
  mesh_main_blade_15.castShadow = options.castShadow ?? true;
  mesh_main_blade_15.receiveShadow = options.receiveShadow ?? true;
  mesh_main_blade_15.userData.sculptComponent = {"id": "main-blade", "name": "Main rotor blade (template)", "level": "macro", "role": "blade", "importance": 0.8, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Main rotor blade (template) (blade)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "rotor-head", "attachment": {"parentId": "rotor-head", "parentSocket": "rotor-head-socket", "localStart": [3.9, 0.3, 0], "localEnd": [3.9, 0.3, 0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 6.4, "height": 0.05, "depth": 0.5, "units": "m", "confidence": 0.7}, "transform": {"position": [3.9, 0.3, 0], "rotation": [0, 0, 0]}, "material": "bladeGrey", "materialLayers": ["bladeGrey"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(108,114,120,1.0)", "secondaryAlbedo": "rgba(90,96,102,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_main_blade_15.add(mesh_main_blade_15);
  meshes["main-blade"] = mesh_main_blade_15;
  colliders["main-blade"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  const endpoint_tail_blade_16 = makeAttachmentEndpoint(null);
  const node_tail_blade_16 = new THREE.Group();
  node_tail_blade_16.name = "Tail rotor blade (template)__pivot";
  node_tail_blade_16.scale.set(1, 1, 1);
  if (endpoint_tail_blade_16) {
    node_tail_blade_16.position.copy(endpoint_tail_blade_16.start);
    node_tail_blade_16.rotation.set(0.0, 0.0, 0.0);
  } else {
    node_tail_blade_16.position.set(0.0, 0.6, 0.0);
    node_tail_blade_16.rotation.set(0.0, 0.0, 0.0);
  }
  node_tail_blade_16.userData.sculptComponent = {"id": "tail-blade", "name": "Tail rotor blade (template)", "level": "macro", "role": "blade", "importance": 0.5, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Tail rotor blade (template) (blade)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-rotor-hub", "attachment": {"parentId": "tail-rotor-hub", "parentSocket": "tail-rotor-hub-socket", "localStart": [0.0, 0.6, 0.0], "localEnd": [0.0, 0.6, 0.0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.12, "height": 1.0, "depth": 0.1, "units": "m", "confidence": 0.7}, "transform": {"position": [0.0, 0.6, 0.0], "rotation": [0, 0, 0]}, "material": "bladeGrey", "materialLayers": ["bladeGrey"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(108,114,120,1.0)", "secondaryAlbedo": "rgba(90,96,102,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_tail_blade_16.userData.actionProfile = {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}};
  (nodes["tail-rotor-hub"] ?? root).add(node_tail_blade_16);
  nodes["tail-blade"] = node_tail_blade_16;
  const mesh_tail_blade_16Geometry = endpoint_tail_blade_16
    ? new THREE.CylinderGeometry(endpoint_tail_blade_16.endRadius, endpoint_tail_blade_16.baseRadius, endpoint_tail_blade_16.length, 32, 12)
    : new THREE.BoxGeometry(1, 1, 1, 12, 12, 12);
  if (!endpoint_tail_blade_16) {
    mesh_tail_blade_16Geometry.scale(0.12, 1.0, 0.1);
  }
  const mesh_tail_blade_16 = new THREE.Mesh(
    mesh_tail_blade_16Geometry,
    materialMap["bladeGrey"] ?? new THREE.MeshStandardMaterial({ color: 0x888888 })
  );
  mesh_tail_blade_16.name = "Tail rotor blade (template)";
  if (endpoint_tail_blade_16) {
    mesh_tail_blade_16.position.copy(endpoint_tail_blade_16.midpoint);
    mesh_tail_blade_16.quaternion.copy(endpoint_tail_blade_16.quaternion);
  }
  mesh_tail_blade_16.castShadow = options.castShadow ?? true;
  mesh_tail_blade_16.receiveShadow = options.receiveShadow ?? true;
  mesh_tail_blade_16.userData.sculptComponent = {"id": "tail-blade", "name": "Tail rotor blade (template)", "level": "macro", "role": "blade", "importance": 0.5, "confidence": 0.7, "primitive": "box", "topologyClass": "assembled-solid", "topologyRationale": "Rigid vehicle part; assembled hard-surface solid.", "geometryDescriptor": {"topologyIntent": "Tail rotor blade (template) (blade)", "edgeTreatment": {"type": "rounded", "bevelRadius": 0.02, "segments": 2}, "deformationStack": [], "uvStrategy": "generated procedural coordinates", "normalStrategy": "vertex normals from generated geometry"}, "parent": "tail-rotor-hub", "attachment": {"parentId": "tail-rotor-hub", "parentSocket": "tail-rotor-hub-socket", "localStart": [0.0, 0.6, 0.0], "localEnd": [0.0, 0.6, 0.0], "contactType": "inset", "embedDepth": 0.02, "gapTolerance": 0.01, "evidenceRefs": ["fq"]}, "dimensions": {"width": 0.12, "height": 1.0, "depth": 0.1, "units": "m", "confidence": 0.7}, "transform": {"position": [0.0, 0.6, 0.0], "rotation": [0, 0, 0]}, "material": "bladeGrey", "materialLayers": ["bladeGrey"], "colorMaterialRecipe": {"dominantAlbedo": "rgba(108,114,120,1.0)", "secondaryAlbedo": "rgba(90,96,102,1.0)", "materialClass": "metal", "materialClassConfidence": 0.65, "evidence": ["fq"], "samplingNotes": "Grey airframe paint read from mid-tone panels."}, "actionProfile": {"animationRole": "static", "pivot": {"mode": "explicit", "localPosition": [0, 0, 0], "axis": [0, 1, 0], "confidence": 0.6}, "transformChannels": {"translate": true, "rotate": true, "scale": false, "bend": false, "twist": false, "detach": false, "visibility": true, "materialState": false}, "sockets": [], "collider": {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"}, "constraints": [], "destruction": {"breakable": false, "breakImpulse": 0.0, "fractureGroup": "", "debrisMaterial": "", "seamRefs": [], "detachableFragments": []}}, "localFeatures": [], "evidenceRefs": ["fq"]};
  node_tail_blade_16.add(mesh_tail_blade_16);
  meshes["tail-blade"] = mesh_tail_blade_16;
  colliders["tail-blade"] = {"type": "box", "offset": [0, 0, 0], "scale": [1, 1, 1], "isTrigger": false, "notes": "coarse proxy"};

  root.userData.sculptRuntime = { nodes, meshes, sockets, colliders, destructionGroups } satisfies ProceduralModelRuntime;
  root.userData.lookDevTargets = {"qualityPriority": "reference-fidelity", "materialPass": {"albedoPaletteRequired": true, "roughnessVariationRequired": true, "normalOrBumpRequired": true, "localOverridesRequired": true, "minimumTextureResolution": 1024, "preferredTextureResolution": 2048, "independentMapChannels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "requiredSurfaceFrequencyBands": ["macro", "meso", "micro"], "geometryReliefRequiredWhenSilhouetteAffected": true, "referencePbrExtraction": {"requiredWhenSourceImagePresent": true, "targetThreshold": 0.7, "stopOnLowConfidence": true, "script": "forge/stage1_intake/extract_pbr_evidence.py", "acceptedLimitation": "single-image extraction is reference-derived inference, not exact photogrammetry"}, "mustAvoid": ["single flat albedo per material", "uniform roughness", "albedo texture reused as roughness/height/normal/AO", "single-frequency random noise", "plastic-looking smooth bark, stone, cloth, foliage, or aged material", "local color/detail described only in prose without material masks", "claiming exact PBR recovery when confidence is below the target threshold"]}, "lightingPass": {"requiredTerms": ["key light", "fill light", "rim or environment light", "exposure", "tone mapping", "background", "contact shadow"], "mustAvoid": ["ambient-only lighting", "flat value range", "missing contact shadow", "reference lighting copied without separating material readability"]}, "screenshotReview": ["Compare albedo palette and local color zones.", "Compare roughness/normal/bump response under light.", "Compare cavity dirt, edge wear, stains, moss, scratches, or other local masks.", "Compare key/fill/rim structure, exposure, tone mapping, background, and contact shadows.", "Capture a neutral-light render to verify material readability without reference lighting.", "Capture a grazing-light close-up to expose flat normals, uniform roughness, tiling, and plastic highlights.", "Capture a reference-matched render from the same camera framing as the source."]};
  root.userData.actionReadiness = {
    note: 'Use root.userData.sculptRuntime.nodes for transforms, sockets for attachments, colliders for physics proxies, and destructionGroups for breakable sets.',
  };
  return root;
}

export function createRES12MRescueHelicopterLookDevLights(
  mode: 'neutral' | 'grazing' | 'reference' = 'neutral',
): THREE.Group {
  const lights = new THREE.Group();
  lights.name = "RES-12M rescue helicopter look-dev lights";
  const hemi = new THREE.HemisphereLight(
    mode === 'reference' ? 0xfff0d6 : 0xf2f4ff,
    0x363b42,
    mode === 'grazing' ? 0.28 : mode === 'reference' ? 0.72 : 0.85,
  );
  lights.add(hemi);
  const key = new THREE.DirectionalLight(
    mode === 'reference' ? 0xffcf8a : 0xfff4e8,
    mode === 'grazing' ? 4.2 : mode === 'reference' ? 2.6 : 2.15,
  );
  if (mode === 'grazing') key.position.set(7.5, 1.1, 4.0);
  else if (mode === 'reference') key.position.set(-4.5, 7.5, 5.0);
  else key.position.set(-4.0, 6.0, 5.5);
  key.castShadow = true;
  key.shadow.mapSize.set(4096, 4096);
  key.shadow.bias = -0.00025;
  key.shadow.normalBias = 0.018;
  key.shadow.radius = 7;
  key.shadow.blurSamples = 24;
  key.shadow.camera.near = 0.5;
  key.shadow.camera.far = 30;
  key.shadow.camera.left = -2.6;
  key.shadow.camera.right = 2.6;
  key.shadow.camera.top = 2.6;
  key.shadow.camera.bottom = -2.6;
  key.shadow.camera.updateProjectionMatrix();
  lights.add(key);
  const fill = new THREE.DirectionalLight(0xa8c4ff, mode === 'grazing' ? 0.12 : 0.42);
  fill.position.set(4.0, 3.0, 3.5);
  lights.add(fill);
  const rim = new THREE.DirectionalLight(0xfff1c4, mode === 'grazing' ? 0.28 : 0.85);
  rim.position.set(0.5, 4.5, -6.0);
  lights.add(rim);
  lights.userData.reviewMode = mode;
  lights.userData.lightingFromPhoto = [{"role": "key", "direction": "upper-left front, ~40deg elevation", "colorTemp": "neutral", "intensity": "moderate", "evidence": ["fq"]}, {"role": "fill", "direction": "ambient bounce", "colorTemp": "neutral", "intensity": "low", "evidence": ["fq"]}, {"role": "environment", "direction": "soft studio IBL", "colorTemp": "neutral", "intensity": "low", "note": "ACES filmic, exposure ~1.0, soft contact shadow", "evidence": ["fq"]}];
  lights.userData.lookDevTargets = {"qualityPriority": "reference-fidelity", "materialPass": {"albedoPaletteRequired": true, "roughnessVariationRequired": true, "normalOrBumpRequired": true, "localOverridesRequired": true, "minimumTextureResolution": 1024, "preferredTextureResolution": 2048, "independentMapChannels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"], "requiredSurfaceFrequencyBands": ["macro", "meso", "micro"], "geometryReliefRequiredWhenSilhouetteAffected": true, "referencePbrExtraction": {"requiredWhenSourceImagePresent": true, "targetThreshold": 0.7, "stopOnLowConfidence": true, "script": "forge/stage1_intake/extract_pbr_evidence.py", "acceptedLimitation": "single-image extraction is reference-derived inference, not exact photogrammetry"}, "mustAvoid": ["single flat albedo per material", "uniform roughness", "albedo texture reused as roughness/height/normal/AO", "single-frequency random noise", "plastic-looking smooth bark, stone, cloth, foliage, or aged material", "local color/detail described only in prose without material masks", "claiming exact PBR recovery when confidence is below the target threshold"]}, "lightingPass": {"requiredTerms": ["key light", "fill light", "rim or environment light", "exposure", "tone mapping", "background", "contact shadow"], "mustAvoid": ["ambient-only lighting", "flat value range", "missing contact shadow", "reference lighting copied without separating material readability"]}, "screenshotReview": ["Compare albedo palette and local color zones.", "Compare roughness/normal/bump response under light.", "Compare cavity dirt, edge wear, stains, moss, scratches, or other local masks.", "Compare key/fill/rim structure, exposure, tone mapping, background, and contact shadows.", "Capture a neutral-light render to verify material readability without reference lighting.", "Capture a grazing-light close-up to expose flat normals, uniform roughness, tiling, and plastic highlights.", "Capture a reference-matched render from the same camera framing as the source."]};
  return lights;
}

// PBR materials (clearcoat/iridescence/transmission/anisotropy) need an environment
// map to visually behave as intended — call this once per renderer and assign the
// result to scene.environment before rendering. No external HDR asset required.
export function createRES12MRescueHelicopterEnvironment(renderer: THREE.WebGLRenderer): THREE.Texture {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
  return texture;
}

// Plan 1.3 §3.2 — auto-framing by bounding box. The Divine Eye can only compare a
// render to the reference if the object is FRAMED consistently (an object framed
// differently scores as wrong even when its shape is right). This positions the camera
// deterministically from the object's bounding box so it fills the frame at a stable
// margin, and sets near/far to the object scale. Call after adding the model to the
// scene, and again on resize (after updating camera.aspect).
export function frameRES12MRescueHelicopterCamera(
  camera: THREE.PerspectiveCamera,
  object: THREE.Object3D,
  options: { margin?: number; azimuthDeg?: number; elevationDeg?: number } = {},
): void {
  const box = new THREE.Box3().setFromObject(object);
  if (box.isEmpty()) return;
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const margin = options.margin ?? 1.15;
  const maxDim = Math.max(size.x, size.y, size.z) * margin;
  const fov = (camera.fov * Math.PI) / 180;
  // distance so the largest object dimension fits vertically in the frame
  const distance = (maxDim / 2) / Math.tan(fov / 2);
  const az = ((options.azimuthDeg ?? 0) * Math.PI) / 180;
  const el = ((options.elevationDeg ?? 0) * Math.PI) / 180;
  const dir = new THREE.Vector3(
    Math.sin(az) * Math.cos(el),
    Math.sin(el),
    Math.cos(az) * Math.cos(el),
  );
  camera.position.copy(center).addScaledVector(dir, distance);
  camera.near = Math.max(0.01, distance - maxDim);
  camera.far = distance + maxDim * 2;
  camera.lookAt(center);
  camera.updateProjectionMatrix();
}

// Plan 1.3 §3.2c — PRESENTATION composer (DOF + bloom). CRITICAL (R-POSTFX): this is
// for the showcase/hero render ONLY. The Divine Eye's EVALUATION render MUST use a
// plain renderer with NO composer — bloom blows highlights and DOF blurs edges, which
// would corrupt the deterministic IoU/DCD/edge/blowout signals. Enable dof/bloom ONLY
// when the reference photo actually exhibits them (detect_reference_effects.py authorizes).
export function createRES12MRescueHelicopterPresentationComposer(
  renderer: THREE.WebGLRenderer,
  scene: THREE.Scene,
  camera: THREE.Camera,
  options: { dof?: boolean; bloom?: boolean; bloomStrength?: number; dofFocus?: number; dofAperture?: number } = {},
): EffectComposer {
  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  if (options.dof) {
    composer.addPass(new BokehPass(scene, camera, {
      focus: options.dofFocus ?? 10.0,
      aperture: options.dofAperture ?? 0.0002,
      maxblur: 0.01,
    }));
  }
  if (options.bloom) {
    const size = new THREE.Vector2();
    renderer.getSize(size);
    composer.addPass(new UnrealBloomPass(size, options.bloomStrength ?? 0.4, 0.4, 0.85));
  }
  return composer;
}

export function configureRES12MRescueHelicopterRenderer(renderer: THREE.WebGLRenderer): void {
  // Load-bearing for view-dependent finishes (anodized / Doppler): without ACES + sRGB
  // the environment reflection reads flat/washed instead of a believable metal response.
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
}

export function createRES12MRescueHelicopterInspectControls(
  camera: THREE.Camera,
  domElement: HTMLElement,
): OrbitControls {
  // View-dependent finishes only read correctly once the user orbits — their color
  // comes from the environment reflection, not albedo, so free rotation matters here.
  const controls = new OrbitControls(camera, domElement);
  controls.enableDamping = true;
  controls.minDistance = 1.0;
  controls.maxDistance = 8.0;
  controls.autoRotate = false;
  return controls;
}
