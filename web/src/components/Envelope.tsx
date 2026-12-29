import { lazy, Suspense, useMemo, useState } from 'react';
import { draws } from '../lib/draws.ts';
import type { Envelope as Data } from '../lib/types.ts';
import type { Spot } from '../three/Terrain.tsx';

const Terrain = lazy(() => import('../three/Terrain.tsx').then((m) => ({ default: m.Terrain })));
const WAYS = ['#1f8f86', '#e39a2d', '#4a6fbd', '#9a5fae', '#7d9a3c', '#c7678a', '#3f7f9e', '#a3764a'];

/** How a function behaves over a grid of inputs, as a landscape or as a flat map. */
export function Envelope({ data, name }: { data: Data; name: string }) {
  const [flat, setFlat] = useState(!draws || !data.y), [spot, setSpot] = useState<Spot | null>(null);
  const colors = useMemo(() => { let n = 0; return data.ways.map((w) => (w.how === 'raised' ? (w.on_purpose ? '#8a9791' : '#c93a22') : w.how === 'stopped' ? '#2a2f2d' : WAYS[n++ % WAYS.length])); }, [data]);
  const x = data.x, y = data.y, xName = x.length ? `length of ${x.name}` : x.name;
  const what = (w: Data['ways'][number]) => (w.how === 'raised' ? `${w.on_purpose ? 'refuses' : 'crashes'}: ${w.type}` : w.how === 'stopped' ? 'never finishes' : '');
  const ok = data.ways.filter((w) => w.how === 'returned').length;
  return <section className="panel envelope" aria-label={`How ${name} behaves`}>
    <header><h2>How it behaves</h2>{draws && y && <div className="tabs" role="group" aria-label="Kind of picture"><button type="button" aria-pressed={!flat} onClick={() => setFlat(false)}>3D</button><button type="button" aria-pressed={flat} onClick={() => setFlat(true)}>Flat</button></div>}</header>
    {flat ? (y ? <Heat data={data} colors={colors} onSpot={setSpot} xName={xName} /> : <Steps data={data} colors={colors} onSpot={setSpot} xName={xName} />) : <Suspense fallback={<div className="terrain" />}><Terrain data={data} colors={colors} onSpot={setSpot} /></Suspense>}
    <p className="reading" aria-live="off">{spot ? <><span>{xName} {x.marks[spot.x]}{y ? `, ${y.name} ${y.marks[spot.y]}` : ''}</span><strong style={{ borderColor: colors[data.way[spot.y][spot.x]] }}>{data.text[spot.y][spot.x] || 'never finishes'}</strong></> : <span>Point at the picture to read a result.</span>}</p>
    <ul className="ways">{ok > 0 && <li><span className="swatches">{data.ways.map((w, i) => w.how === 'returned' && <i key={i} style={{ background: colors[i] }} />)}</span>{ok === 1 ? 'One way through the code' : `${ok} ways through the code`}</li>}{data.ways.map((w, i) => w.how !== 'returned' && <li key={i}><span className="swatches"><i style={{ background: colors[i] }} /></span>{what(w)}</li>)}</ul>
    {data.fixed.length > 0 && <p className="fine">Kept the same: {data.fixed.map(([n, v]) => `${n} ${v}`).join(', ')}</p>}
  </section>;
}

type Drawn = { data: Data; colors: string[]; onSpot(s: Spot | null): void; xName: string };
const every = (n: number, most: number) => { const k = Math.max(1, Math.ceil(n / most)); return Array.from({ length: n }, (_, i) => i).filter((i) => i % k === 0); };

function Heat({ data, colors, onSpot, xName }: Drawn) {
  const nx = data.x.marks.length, y = data.y!, ny = y.marks.length, W = 560, left = 104, top = 8, cw = (W - left - 8) / nx, ch = Math.min(38, 260 / ny), H = top + ny * ch;
  const values = data.height.flat().filter((v): v is number => v !== null), low = Math.min(...values), high = Math.max(...values), pale = (v: number | null) => (v === null || high === low ? 1 : 0.38 + 0.62 * ((v - low) / (high - low)));
  return <svg className="flat" viewBox={`0 0 ${W} ${H + 50}`} role="img" aria-label={`Results of ${xName} against ${y.name}. ${data.ways.length} ${data.ways.length === 1 ? 'way' : 'ways'} through the code.`} onPointerLeave={() => onSpot(null)}>
    {data.way.map((row, j) => row.map((w, i) => <rect key={`${i}-${j}`} x={left + i * cw} y={top + j * ch} width={cw - (nx > 20 ? 0.6 : 1.5)} height={ch - 1.5} rx={1.5} fill={colors[w]} opacity={pale(data.height[j][i])} onPointerEnter={() => onSpot({ x: i, y: j })} />))}
    {every(ny, 9).map((j) => <text key={j} x={left - 10} y={top + (j + 0.5) * ch + 4} textAnchor="end">{y.marks[j]}</text>)}{every(nx, 8).map((i) => <text key={i} x={left + (i + 0.5) * cw} y={H + 18} textAnchor="middle">{data.x.marks[i]}</text>)}
    <text className="name" x={left + (W - left) / 2} y={H + 42} textAnchor="middle">{xName}</text><text className="name" x={8} y={H + 18}>{y.name}</text>
  </svg>;
}

/** With one input, a simple step chart says it best. */
function Steps({ data, colors, onSpot, xName }: Drawn) {
  const row = data.height[0], n = row.length, W = 560, H = 230, left = 70, bottom = 46, names = data.answers, numbers = row.filter((v): v is number => v !== null);
  const low = names.length ? 0 : Math.min(0, ...numbers), high = names.length ? names.length - 1 : Math.max(0, ...numbers), span = high - low || 1, at = (v: number) => 14 + (1 - (v - low) / span) * (H - bottom - 30), step = (W - left - 10) / n;
  const marks = names.length ? names.map((_, i) => i) : [low, low + span / 2, high];
  return <svg className="flat" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Result for each ${xName}. ${data.ways.length} ${data.ways.length === 1 ? 'way' : 'ways'} through the code.`} onPointerLeave={() => onSpot(null)}>
    {marks.map((v) => <g key={v}><line x1={left} x2={W - 6} y1={at(v)} y2={at(v)} className="grid" /><text x={left - 9} y={at(v) + 4} textAnchor="end">{names.length ? names[v].replace(/^'|'$/g, '') : Number(v.toPrecision(3)).toLocaleString('en-US')}</text></g>)}
    {row.map((v, i) => <g key={i} onPointerEnter={() => onSpot({ x: i, y: 0 })}><rect x={left + i * step} y={0} width={step} height={H - bottom} fill="transparent" />{v === null ? <path d={`M${left + (i + 0.5) * step - 4} ${H - bottom - 14}l8 8m0-8l-8 8`} stroke={colors[data.way[0][i]]} strokeWidth="2.500" /> : <rect x={left + i * step + 0.5} y={at(v) - 2.500} width={Math.max(2, step - 1)} height={5} rx={1.500} fill={colors[data.way[0][i]]} />}</g>)}
    {every(n, 9).map((i) => <text key={i} x={left + (i + 0.5) * step} y={H - bottom + 18} textAnchor="middle">{data.x.marks[i]}</text>)}<text className="name" x={left + (W - left) / 2} y={H - 4} textAnchor="middle">{xName}</text>
  </svg>;
}
