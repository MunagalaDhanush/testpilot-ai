import * as THREE from 'three';
/** What every 3D scene here shares: size, sharpness, pausing when out of sight, and cleaning up. */
export type Frame = (time: number, step: number) => void;
export function stage(box: HTMLElement, camera: THREE.PerspectiveCamera, onSize?: (w: number, h: number) => void) {
  const calm = matchMedia('(prefers-reduced-motion: reduce)'), gl = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' }), scene = new THREE.Scene();
  gl.setPixelRatio(Math.min(devicePixelRatio, 1.75)); gl.toneMapping = THREE.ACESFilmicToneMapping; box.append(gl.domElement); let frame: Frame = () => {}, id = 0, last = 0, time = 4, seen = true, slow = 0, ratio = Math.min(devicePixelRatio, 1.75);
  const draw = () => gl.render(scene, camera);
  const loop = (now: number) => {
    id = 0; const step = Math.min(0.05, (now - last) / 1000 || 0.016); last = now; time += step; frame(time, step); draw();
    // A slow device gets a softer picture instead of a stuttering one.
    if (step > 0.034) { if (++slow > 24 && ratio > 0.8) { ratio *= 0.75; gl.setPixelRatio(ratio); slow = 0; } } else slow = Math.max(0, slow - 1);
    wake();
  };
  const wake = () => { if (!id && seen && !document.hidden && !calm.matches) id = requestAnimationFrame(loop); }, still = () => { frame(time, 0); draw(); };
  const size = new ResizeObserver(() => { const w = box.clientWidth, h = box.clientHeight; if (!w || !h) return; gl.setSize(w, h); camera.aspect = w / h; onSize?.(w, h); camera.updateProjectionMatrix(); camera.updateMatrixWorld(); still(); }); size.observe(box);
  const eye = new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) { last = performance.now(); wake(); } }); eye.observe(box); const vis = () => { last = performance.now(); wake(); }; document.addEventListener('visibilitychange', vis);
  return { scene, gl, still, calm: () => calm.matches, start(f: Frame) { frame = f; still(); last = performance.now(); wake(); }, end() { cancelAnimationFrame(id); id = -1; size.disconnect(); eye.disconnect(); document.removeEventListener('visibilitychange', vis); scene.traverse((o) => { const m = o as THREE.Mesh; m.geometry?.dispose(); ([] as THREE.Material[]).concat(m.material ?? []).forEach((x) => x.dispose()); }); gl.dispose(); gl.forceContextLoss(); gl.domElement.remove(); } };
}
