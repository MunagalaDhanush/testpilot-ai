import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { stage } from './stage.ts';

/** How wide the body is at each point, from nose to tail. The smoke uses the same shape. */
const radius = (x: number) => 0.46 * smooth(-3.1, -1.1, x) * (1 - 0.5 * smooth(1.6, 3.1, x));
const smooth = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const LINES = 120;
const POINTS = 110;

const VERTEX = `
attribute float along; attribute float side; attribute vec2 start; attribute float seed;
uniform float tilt, time, stall, width; uniform vec2 screen;
varying float vAlong, vBreak, vSide, vSeed;
float hump(float x) { return .46 * smoothstep(-3.1, -1.1, x) * (1. - .5 * smoothstep(1.6, 3.1, x)); }
vec3 at(float t) {
  float x = mix(-7.5, 10.5, t), c = cos(tilt), s = sin(tilt);
  // The body turns, so its center line moves up at the nose and down at the tail.
  float inside = smoothstep(-3.6, -2.4, x) * (1. - smoothstep(2.8, 5.5, x)), middle = -tan(tilt) * clamp(x, -3.4, 3.4);
  float y = start.x + middle * .34 * smoothstep(-5., -2., x), z = start.y, dy = y - middle * inside, r = length(vec2(dy, z)), R = hump(x) * 1.18, grown = sqrt(r * r + R * R);
  vec2 off = vec2(dy, z) / max(r, .001) * (grown - r);
  // Air parts above and below the wing.
  float wing = smoothstep(-1.2, .8, x) * (1. - smoothstep(1.9, 3.4, x)) * (1. - smoothstep(1.7, 2.5, abs(z))) * exp(-abs(dy) * 1.5);
  y += off.x + sign(dy + .001) * wing * .2; z += off.y;
  // Tilted too far, the air above lets go and tumbles.
  float gone = stall * smoothstep(-1.4, 2.6, x) * smoothstep(-.35, .5, dy) * (1. - smoothstep(1.6, 2.9, abs(z)));
  float p = x * 1.7 - time * 5.2 + seed * 40.;
  y += gone * (.42 * sin(p) + .3 * sin(p * 2.3 + seed * 9.)) * smoothstep(-1., 6., x) * 1.5 + gone * .5;
  z += gone * .55 * sin(p * 1.4 + seed * 21.) * smoothstep(-1., 6., x);
  vBreak = gone;
  return vec3(x, y, z);
}
void main() {
  vAlong = along; vSide = side; vSeed = seed;
  vec4 a = projectionMatrix * modelViewMatrix * vec4(at(along), 1.), b = projectionMatrix * modelViewMatrix * vec4(at(along + .006), 1.);
  vec2 d = normalize((b.xy / b.w - a.xy / a.w) * screen + vec2(.0001, 0.));
  a.xy += vec2(-d.y, d.x) * side * width / screen * a.w;
  gl_Position = a;
}`;
const FRAGMENT = `
uniform float time; uniform vec3 calm, rough;
varying float vAlong, vBreak, vSide, vSeed;
void main() {
  float ends = smoothstep(.06, .3, vAlong) * (1. - smoothstep(.72, 1., vAlong)), puff = .55 + .45 * sin(vAlong * 46. - time * 5.4 + vSeed * 60.);
  float soft = 1. - vSide * vSide;
  gl_FragColor = vec4(mix(calm, rough, smoothstep(.08, .5, vBreak)), ends * soft * (.34 + .5 * puff) * (1. - .25 * vBreak));
}`;

/** An aircraft of my own design: a slim white body, a delta wing, and a test probe on the nose. */
function aircraft() {
  const g = new THREE.Group();
  const white = new THREE.MeshPhysicalMaterial({ color: 0xf7f8f5, roughness: 0.32, metalness: 0.06, clearcoat: 0.7, clearcoatRoughness: 0.25 });
  const ink = new THREE.MeshStandardMaterial({ color: 0x16211e, roughness: 0.42, metalness: 0.2 });
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x0f3a3a, roughness: 0.08, metalness: 0.3, clearcoat: 1 });
  const add = (geometry: THREE.BufferGeometry, material: THREE.Material, place?: (m: THREE.Mesh) => void) => { const m = new THREE.Mesh(geometry, material); place?.(m); g.add(m); return m; };

  const profile: THREE.Vector2[] = [];
  for (let i = 0; i <= 60; i++) { const x = -3.1 + (6.2 * i) / 60; profile.push(new THREE.Vector2(Math.max(0.001, radius(x)), x)); }
  add(new THREE.LatheGeometry(profile, 56), white, (m) => { m.rotation.z = -Math.PI / 2; });
  add(new THREE.CylinderGeometry(0.17, 0.215, 0.2, 40, 1, true), ink, (m) => { m.rotation.z = -Math.PI / 2; m.position.x = 3.16; (m.material as THREE.Material).side = THREE.DoubleSide; });
  add(new THREE.CircleGeometry(0.17, 36), new THREE.MeshBasicMaterial({ color: 0x050908 }), (m) => { m.rotation.y = Math.PI / 2; m.position.x = 3.12; });
  // The striped probe is where a test aircraft measures clean air.
  for (let i = 0; i < 7; i++) add(new THREE.CylinderGeometry(0.022, 0.022, 0.18, 14), i % 2 ? white : ink, (m) => { m.rotation.z = Math.PI / 2; m.position.x = -3.12 - 0.18 * i; });
  add(new THREE.SphereGeometry(1, 36, 24), glass, (m) => { m.scale.set(0.62, 0.21, 0.2); m.position.set(-1.25, 0.37, 0); m.rotation.z = -0.06; });

  const panel = (points: [number, number][], thick: number) => {
    const s = new THREE.Shape(points.map(([a, b]) => new THREE.Vector2(a, b)));
    return new THREE.ExtrudeGeometry(s, { depth: thick, bevelEnabled: true, bevelThickness: 0.022, bevelSize: 0.03, bevelSegments: 3 });
  };
  const wing: [number, number][] = [[-1.05, 0.3], [1.55, 2.35], [2.1, 2.35], [2.2, 0.3]], tail: [number, number][] = [[2.05, 0.12], [2.85, 0.92], [3.2, 0.92], [3.12, 0.12]], fin: [number, number][] = [[1.55, 0.22], [2.62, 1.45], [3.14, 1.45], [3.08, 0.2]];
  for (const side of [1, -1]) {
    add(panel(wing, 0.035), white, (m) => { m.rotation.x = Math.PI / 2; m.scale.y = side; m.position.y = -0.06; });
    add(panel([[1.5, 1.98], [1.62, 2.37], [2.12, 2.37], [2.12, 1.98]], 0.042), ink, (m) => { m.rotation.x = Math.PI / 2; m.scale.y = side; m.position.y = -0.056; });
    add(panel(tail, 0.028), white, (m) => { m.rotation.x = Math.PI / 2; m.scale.y = side; m.position.y = 0.06; });
  }
  add(panel(fin, 0.03), white, (m) => { m.position.z = -0.015; });
  add(panel([[2.3, 1.08], [2.62, 1.47], [3.15, 1.47], [3.13, 1.08]], 0.036), ink, (m) => { m.position.z = -0.018; });
  return g;
}

/** The home page picture: smoke flowing past an aircraft. Moving the pointer up lifts the nose. */
export function Tunnel({ dark }: { dark: boolean }) {
  const ref = useRef<HTMLDivElement>(null), night = useRef(dark);
  night.current = dark;
  useEffect(() => {
    const box = ref.current!, camera = new THREE.PerspectiveCamera(30, 1, 0.1, 80), plane = aircraft();
    const s = stage(box, camera, (w, h) => {
      // On a wide screen the aircraft keeps to the right of the words.
      const wide = w > 900;
      camera.position.set(wide ? -5.2 : -3.4, 2.5, wide ? 13.8 : 15.5);
      camera.lookAt(wide ? -2.75 : 0.2, wide ? 0.05 : -0.1, 0);
      uniforms.screen.value.set(w, h); uniforms.width.value = wide ? 1.7 : 1.3;
    });
    s.scene.add(plane, new THREE.HemisphereLight(0xffffff, 0xff7a3c, 1.5));
    const sun = new THREE.DirectionalLight(0xffffff, 2.6); sun.position.set(-3, 7, 5);
    const rim = new THREE.DirectionalLight(0xffc7a0, 1.2); rim.position.set(5, 1, -6);
    s.scene.add(sun, rim);

    const n = LINES * POINTS * 2, along = new Float32Array(n), side = new Float32Array(n), start = new Float32Array(n * 2), seed = new Float32Array(n), index: number[] = [];
    let q = 0;
    for (let l = 0; l < LINES; l++) {
      // Most of the smoke starts close to the aircraft, in level sheets like a real tunnel.
      const row = l % 10, y = -1.35 + row * 0.33 + Math.sin(l * 7.3) * 0.04, z = -2.9 + Math.floor(l / 10) * 0.53 + Math.sin(l * 3.1) * 0.06, r = (l * 0.61803) % 1;
      for (let p = 0; p < POINTS; p++) for (const d of [-1, 1]) {
        along[q] = p / (POINTS - 1); side[q] = d; start[q * 2] = y; start[q * 2 + 1] = z; seed[q] = r;
        if (p && d === 1) index.push(q - 3, q - 2, q - 1, q - 2, q, q - 1);
        q++;
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute('along', new THREE.BufferAttribute(along, 1)); g.setAttribute('side', new THREE.BufferAttribute(side, 1));
    g.setAttribute('start', new THREE.BufferAttribute(start, 2)); g.setAttribute('seed', new THREE.BufferAttribute(seed, 1)); g.setIndex(index);
    const uniforms = { tilt: { value: 0 }, time: { value: 0 }, stall: { value: 0 }, width: { value: 1.6 }, screen: { value: new THREE.Vector2(1, 1) }, calm: { value: new THREE.Color(0xfff6ee) }, rough: { value: new THREE.Color(0x16211e) } };
    const smoke = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms, vertexShader: VERTEX, fragmentShader: FRAGMENT, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
    smoke.frustumCulled = false; s.scene.add(smoke);

    let wanted: number | null = null, tilt = 0.09, quiet = 0;
    const onMove = (e: PointerEvent) => { const r = box.getBoundingClientRect(); if (e.clientY > r.bottom || e.clientY < r.top) return; wanted = 0.44 - ((e.clientY - r.top) / r.height) * 0.46; quiet = 0; };
    addEventListener('pointermove', onMove, { passive: true });
    s.start((time, step) => {
      quiet += step; if (quiet > 5) wanted = null;
      // Left alone, it slowly climbs until the air lets go, and then recovers.
      const own = 0.1 + 0.17 * (0.5 - 0.5 * Math.cos(time * 0.42)), aim = wanted ?? own;
      tilt += (aim - tilt) * Math.min(1, step * 2.6);
      const stall = smooth(0.2, 0.34, tilt), shake = stall * 0.014;
      plane.rotation.set(Math.sin(time * 0.7) * 0.035 + Math.sin(time * 31) * shake, 0, -tilt + Math.sin(time * 27) * shake * 0.6);
      plane.position.y = Math.sin(time * 0.9) * 0.035;
      uniforms.tilt.value = tilt; uniforms.time.value = time; uniforms.stall.value = stall;
      uniforms.rough.value.set(night.current ? 0x0c1413 : 0x16211e);
    });
    return () => { removeEventListener('pointermove', onMove); s.end(); };
  }, []);
  return <div className="tunnel" ref={ref} aria-hidden="true" />;
}
