import { useEffect, useRef } from 'react';
/** Grains of light that carry the companion between its button and its panel. */
export function Flight({ from, to, onDone }: { from: DOMRect; to: DOMRect; onDone(): void }) {
  const ref = useRef<HTMLCanvasElement>(null), done = useRef(onDone); done.current = onDone;
  useEffect(() => {
    const el = ref.current!, c = el.getContext('2d')!, k = Math.min(devicePixelRatio, 2); el.width = innerWidth * k; el.height = innerHeight * k; c.scale(k, k); const time = 720, mid = (r: DOMRect) => ({ x: r.x + r.width / 2, y: r.y + r.height / 2 }), a = mid(from), b = mid(to);
    const dots = Array.from({ length: 240 }, () => ({ d: Math.random() * 0.34, ax: a.x + (Math.random() - 0.5) * from.width * 0.8, ay: a.y + (Math.random() - 0.5) * from.height * 0.8, bx: b.x + (Math.random() - 0.5) * to.width * 0.55, by: b.y + (Math.random() - 0.5) * to.height * 0.8, w: (Math.random() - 0.5) * 190, r: 0.8 + Math.random() * 1.7, pink: Math.random() < 0.55 })); let id = 0; const start = performance.now();
    const step = (now: number) => { const t = (now - start) / time; c.clearRect(0, 0, innerWidth, innerHeight); for (const p of dots) { const u = Math.max(0, Math.min(1, (t - p.d) / 0.66)), e = u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2, s = Math.sin(u * Math.PI); c.globalAlpha = Math.min(1, s * 1.6); c.fillStyle = p.pink ? '#ff6a2b' : '#2fa79c'; c.beginPath(); c.arc(p.ax + (p.bx - p.ax) * e + s * p.w * 0.5, p.ay + (p.by - p.ay) * e + s * p.w, p.r, 0, 7); c.fill(); } if (t < 1) id = requestAnimationFrame(step); else done.current(); }; id = requestAnimationFrame(step); return () => cancelAnimationFrame(id);
  }, [from, to]);
  return <canvas className="flight" ref={ref} aria-hidden="true" />;
}
