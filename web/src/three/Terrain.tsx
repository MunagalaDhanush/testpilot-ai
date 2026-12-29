import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import type { Envelope } from '../lib/types.ts';
import { stage } from './stage.ts';

export type Spot = { x: number; y: number };
const SIZE = 5.4;

/** The result of a function as a landscape of blocks. Each color is another way through the code. */
export function Terrain({ data, colors, onSpot }: { data: Envelope; colors: string[]; onSpot(s: Spot | null): void }) {
  const ref = useRef<HTMLDivElement>(null), labels = useRef<HTMLDivElement>(null), report = useRef(onSpot);
  report.current = onSpot;
  const [touched, setTouched] = useState(false);
  useEffect(() => {
    const box = ref.current!, nx = data.x.marks.length, ny = data.y?.marks.length ?? 1, camera = new THREE.PerspectiveCamera(32, 1, 0.1, 60);
    let turn = -0.62, rise = 0.62;
    const aim = () => { const r = 11.4; camera.position.set(Math.sin(turn) * Math.cos(rise) * r, Math.sin(rise) * r + 0.4, Math.cos(turn) * Math.cos(rise) * r); camera.lookAt(0, 0.55, 0); camera.updateMatrixWorld(); place(); };
    const s = stage(box, camera, () => aim());
    const values = data.height.flat().filter((v): v is number => v !== null), low = Math.min(0, ...values), high = Math.max(0, ...values), span = high - low || 1, tall = (v: number) => (v / span) * 2.7, floor = tall(low);
    const wx = SIZE / nx, depth = ny > 8 ? SIZE : Math.min(SIZE, ny * 1.15), wz = depth / ny, gap = nx > 14 ? 0.94 : 0.86;
    const blocks = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0), new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0.02 }), nx * ny), at = new THREE.Object3D(), tint = new THREE.Color();
    s.scene.add(blocks, new THREE.HemisphereLight(0xffffff, 0x9aa8a2, 1.7));
    const sun = new THREE.DirectionalLight(0xffffff, 2.1); sun.position.set(-4, 8, 3); s.scene.add(sun);
    const ground = new THREE.GridHelper(SIZE + 0.5, 12, 0x8b9a93, 0x8b9a93); (ground.material as THREE.Material).transparent = true; (ground.material as THREE.Material).opacity = 0.28; ground.scale.z = (depth + 0.5) / (SIZE + 0.5); s.scene.add(ground);
    let grown = s.calm() ? 1 : 0, over = -1;
    const lay = () => {
      for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
        const v = data.height[j][i], k = j * nx + i, wait = Math.min(1, Math.max(0, grown * 1.7 - ((i / nx) * 0.45 + (j / ny) * 0.25))), ease = 1 - (1 - wait) ** 3;
        const h = v === null ? 0.05 : tall(v) * ease;
        at.position.set(-SIZE / 2 + (i + 0.5) * wx, v === null ? floor - 0.05 : h < 0 ? h : 0, -depth / 2 + (j + 0.5) * wz);
        at.scale.set(wx * gap, Math.max(0.035, Math.abs(h)), wz * gap); at.updateMatrix(); blocks.setMatrixAt(k, at.matrix);
        blocks.setColorAt(k, tint.set(colors[data.way[j][i]] ?? '#888').lerp(new THREE.Color(0xffffff), k === over ? 0.42 : 0));
      }
      blocks.instanceMatrix.needsUpdate = true; if (blocks.instanceColor) blocks.instanceColor.needsUpdate = true;
    };
    // Axis names are normal text, moved to follow the picture.
    const spots: { el: HTMLElement; p: THREE.Vector3 }[] = [], holder = labels.current!; holder.replaceChildren();
    const say = (text: string, p: THREE.Vector3, name = false) => { const el = document.createElement('span'); el.textContent = text; if (name) el.className = 'axis'; holder.append(el); spots.push({ el, p }); };
    const ticks = (n: number, most: number) => { const every = Math.max(1, Math.ceil(n / most)); return Array.from({ length: n }, (_, i) => i).filter((i) => i % every === 0); }, edge = depth / 2 + 0.42;
    for (const i of ticks(nx, 6)) say(data.x.marks[i], new THREE.Vector3(-SIZE / 2 + (i + 0.5) * wx, floor, edge));
    say(data.x.length ? `length of ${data.x.name}` : data.x.name, new THREE.Vector3(0, floor, edge + 0.85), true);
    if (data.y) { for (const j of ticks(ny, 6)) say(data.y.marks[j], new THREE.Vector3(SIZE / 2 + 0.42, floor, -depth / 2 + (j + 0.5) * wz)); say(data.y.name, new THREE.Vector3(SIZE / 2 + 1.25, floor, 0), true); }
    const v3 = new THREE.Vector3();
    function place() { for (const { el, p } of spots) { v3.copy(p).project(camera); el.style.transform = `translate(-50%, -50%) translate(${((v3.x + 1) / 2) * box.clientWidth}px, ${((1 - v3.y) / 2) * box.clientHeight}px)`; } }

    const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
    let drag: { x: number; y: number } | null = null;
    const move = (e: PointerEvent) => {
      if (drag) { turn -= (e.clientX - drag.x) * 0.008; rise = Math.min(1.45, Math.max(0.12, rise + (e.clientY - drag.y) * 0.006)); drag = { x: e.clientX, y: e.clientY }; aim(); s.still(); return; }
      const r = box.getBoundingClientRect(); mouse.set(((e.clientX - r.x) / r.width) * 2 - 1, 1 - ((e.clientY - r.y) / r.height) * 2); ray.setFromCamera(mouse, camera);
      blocks.computeBoundingSphere(); const hit = ray.intersectObject(blocks)[0]?.instanceId ?? -1;
      if (hit !== over) { over = hit; lay(); s.still(); report.current(hit < 0 ? null : { x: hit % nx, y: Math.floor(hit / nx) }); }
    };
    const down = (e: PointerEvent) => { drag = { x: e.clientX, y: e.clientY }; box.setPointerCapture(e.pointerId); setTouched(true); }, up = () => { drag = null; }, out = () => { if (over >= 0) { over = -1; lay(); s.still(); } report.current(null); };
    box.addEventListener('pointerdown', down); box.addEventListener('pointermove', move); box.addEventListener('pointerup', up); box.addEventListener('pointercancel', up); box.addEventListener('pointerleave', out);
    aim(); lay();
    s.start((_, step) => { if (grown < 1) { grown = Math.min(1, grown + step * 0.75); lay(); } });
    return () => s.end();
  }, [data, colors]);
  return <div className="terrain"><div ref={ref} className="terrain-box" /><div ref={labels} className="terrain-labels" aria-hidden="true" />{!touched && <p className="hint">Drag to turn it</p>}</div>;
}
