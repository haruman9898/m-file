import * as THREE from 'three';
import {
  createRES12MRescueHelicopterModel as make,
  createRES12MRescueHelicopterLookDevLights as lights,
  createRES12MRescueHelicopterEnvironment as env,
  frameRES12MRescueHelicopterCamera as frame,
  configureRES12MRescueHelicopterRenderer as cfg,
} from '../src/createObjectModel';
const q = new URLSearchParams(location.search);
const az = parseFloat(q.get('az') ?? '40'), el = parseFloat(q.get('el') ?? '12');
const W = 1280, H = 853;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(W, H); renderer.shadowMap.enabled = true; cfg(renderer);
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xdfe3e6);
scene.environment = env(renderer);
const model = make({ castShadow: true, receiveShadow: true, wireframe: q.get('wire') === '1' });
scene.add(model);
scene.add(lights('reference'));
const ground = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.ShadowMaterial({ opacity: 0.25 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = 0; ground.receiveShadow = true; if (q.get('noground') !== '1') scene.add(ground);
const cam = new THREE.PerspectiveCamera(parseFloat(q.get('fov') ?? '30'), W / H, 0.1, 500);
frame(cam, model, { margin: parseFloat(q.get('m') ?? '1.0'), azimuthDeg: az, elevationDeg: el });
renderer.render(scene, cam); renderer.render(scene, cam);
let tris = 0; model.traverse((o: any) => { if (o.isMesh) { const g = o.geometry; tris += (g.index ? g.index.count : g.attributes.position.count) / 3; } });
(window as any).__stats = { tris: Math.round(tris), draws: renderer.info.render.calls };
(window as any).__ready = true;
const rows: any[] = [];
model.traverse((o: any) => { if (o.isMesh) { const b = new THREE.Box3().setFromObject(o); const s = b.getSize(new THREE.Vector3()), c = b.getCenter(new THREE.Vector3()); rows.push([o.name || o.parent?.name, c.toArray().map((v: number) => +v.toFixed(2)), s.toArray().map((v: number) => +v.toFixed(2))]); } });
(window as any).__boxes = rows;
