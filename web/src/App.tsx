import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { Companion } from './components/Companion.tsx';
import { Flight } from './components/Flight.tsx';
import { Footer, Logo, Steps, Theme } from './components/Frame.tsx';
import { fresh } from './components/Open.tsx';
import { Icon } from './components/ui.tsx';
import { health as findHealth, OFF, type Health } from './lib/api.ts';
import { useBench, type Bench } from './lib/bench.ts';
import { ask, engineReason, engineStage, onStage, startEngine } from './lib/engine.ts';
import { keep, load } from './lib/store.ts';
import type { Sample, View, Work } from './lib/types.ts';
import { Home } from './pages/Home.tsx';
import { Info } from './pages/Info.tsx';
import { ChangesView } from './views/Changes.tsx';
import { FunctionView } from './views/Function.tsx';
import { MapView } from './views/Map.tsx';
import { QuestionsView } from './views/Questions.tsx';
import { ShipView } from './views/Ship.tsx';
import { StrengthView } from './views/Strength.tsx';

export type ViewProps = { bench: Bench; work: Work; id?: string; health: Health; go(view: View, id?: string): void; look(finding: string | null, fn?: string): void };
type Place = { page: 'home' } | { page: 'work'; id: string; view: View; item?: string } | { page: 'help'; topic: string };
const VIEWS = { map: MapView, function: FunctionView, changes: ChangesView, questions: QuestionsView, strength: StrengthView, ship: ShipView };
const TITLES: Record<View, string> = { map: 'What your code does', function: 'One function up close', changes: 'What this change really changes', questions: 'What did you mean?', strength: 'Would the tests notice?', ship: 'Tests, ready to use' };
const read = (): Place => { const [, a, b, c, d] = location.hash.split('/'); return a === 'work' && b ? { page: 'work', id: b, view: c in VIEWS ? (c as View) : 'map', item: d ? decodeURIComponent(d) : undefined } : a === 'help' ? { page: 'help', topic: b ?? 'faq' } : { page: 'home' }; };
const wide = () => innerWidth >= 1200, calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const LOADING = { off: 'Starting', python: 'Getting Python ready. The first time, this downloads about 5 MB.', engine: 'Setting up the test engine', ready: 'Reading your code', failed: '' };

export function App() {
  const [place, setPlace] = useState<Place>(read), [works, setWorks] = useState<Work[]>(load), [health, setHealth] = useState<Health>(OFF), [full, setFull] = useState(false), [problem, setProblem] = useState('');
  const [theme, setTheme] = useState<'light' | 'dark'>(() => { try { const t = localStorage.getItem('testpilot-theme'); if (t === 'light' || t === 'dark') return t; } catch { /* not allowed here */ } return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'; }), dark = theme === 'dark';
  useEffect(() => { document.documentElement.dataset.look = theme; document.documentElement.style.colorScheme = theme; }, [theme]);
  const flip = () => setTheme((t) => { const n = t === 'dark' ? 'light' : 'dark'; try { localStorage.setItem('testpilot-theme', n); } catch { /* not allowed here */ } return n; });
  useEffect(() => { void findHealth().then(setHealth); const f = () => setPlace(read()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  // Python starts loading once the home page is quiet, so that the first run feels quick.
  useEffect(() => { const t = setTimeout(startEngine, place.page === 'work' ? 0 : 2500); return () => clearTimeout(t); }, [place.page]);
  const stage = useSyncExternalStore(onStage, engineStage);

  const timer = useRef(0), change = useCallback((id: string, part: Partial<Work>) => setWorks((l) => l.map((w) => (w.id === id ? { ...w, ...part, changed: Date.now() } : w))), []);
  useEffect(() => { clearTimeout(timer.current); timer.current = window.setTimeout(() => setFull(!keep(works)), 300); return () => clearTimeout(timer.current); }, [works]);
  useEffect(() => { const f = () => { keep(works); }; addEventListener('pagehide', f); return () => removeEventListener('pagehide', f); }, [works]);
  const work = place.page === 'work' ? works.find((w) => w.id === place.id) ?? null : null, bench = useBench(work, change);
  const move = useCallback((hash: string) => { location.hash = hash; scrollTo({ top: 0 }); }, []);
  const go = useCallback((view: View, id?: string) => { if (!work) return; move(`/work/${work.id}/${view}${id ? `/${encodeURIComponent(id)}` : ''}`); requestAnimationFrame(() => document.getElementById('title')?.focus({ preventScroll: true })); }, [work?.id, move]); // eslint-disable-line react-hooks/exhaustive-deps
  const begin = (w: Work) => { setWorks((l) => [w, ...l]); move(`/work/${w.id}/${w.before ? 'changes' : 'map'}`); };
  async function sample(name: string) { setProblem(''); const had = works.find((w) => w.from === 'sample' && w.link === undefined && w.note === `sample:${name}`); if (had) { move(`/work/${had.id}/${had.before ? 'changes' : 'map'}`); return; } try { const s = await ask<Sample>('sample', { name }); begin(fresh({ name: s.title, from: 'sample', note: `sample:${name}`, files: s.files, before: s.before })); } catch (e) { setProblem(e instanceof Error ? e.message : 'Python could not start.'); } }

  // The question on screen, so that the companion talks about that one and not the next.
  const [seen, setSeen] = useState<{ finding: string; fn?: string } | null>(null), look = useCallback((finding: string | null, fn?: string) => setSeen(finding ? { finding, fn } : null), []);

  // The companion comes and goes as grains of light.
  const [here, setHere] = useState(false), [leaving, setLeaving] = useState(false), [flight, setFlight] = useState<{ from: DOMRect; to: DOMRect } | null>(null), call = useRef<HTMLButtonElement>(null), chosen = useRef(false);
  const corner = () => new DOMRect(innerWidth - 84, innerHeight - 84, 60, 60), panel = () => document.querySelector('.companion .stage-top')?.getBoundingClientRect() ?? new DOMRect(innerWidth - 360, 80, 340, 210);
  const come = () => { chosen.current = true; const from = call.current?.getBoundingClientRect() ?? corner(); setHere(true); if (!calm()) requestAnimationFrame(() => setFlight({ from, to: panel() })); };
  const leave = () => { chosen.current = true; if (calm()) { setHere(false); return; } setLeaving(true); setFlight({ from: panel(), to: corner() }); setTimeout(() => { setHere(false); setLeaving(false); requestAnimationFrame(() => call.current?.focus({ preventScroll: true })); }, 430); };
  useEffect(() => { if (place.page === 'work' && wide() && !chosen.current) setHere(true); if (place.page !== 'work' && !chosen.current) setHere(false); if (place.page === 'work' && !wide()) setHere(false); }, [place.page, place.page === 'work' && place.view]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape' && here && !wide()) leave(); }; addEventListener('keydown', k); return () => removeEventListener('keydown', k); });
  useEffect(() => { document.title = work ? `${work.name}, TestPilot` : 'TestPilot'; }, [work?.name]); // eslint-disable-line react-hooks/exhaustive-deps

  const view = place.page === 'work' ? place.view : 'map', View = VIEWS[view], help = (p: string) => move(`/help/${p}`), home = () => move('/');
  // A finding opened from another page belongs to the questions view, and a function to the function view.
  const tick = useMemo(() => `${Object.keys(bench.explored).length}|${bench.summary.waiting}|${bench.summary.bugs}|${bench.summary.tests}|${Object.keys(bench.strengths).length}|${bench.changes?.length}|${bench.doing}|${bench.version}`, [bench]);
  const guide = here && <Companion place={place.page === 'work' ? view : 'home'} id={view === 'function' && place.page === 'work' ? place.item : view === 'questions' ? seen?.fn : undefined} finding={view === 'questions' ? seen?.finding : undefined} tick={tick} busy={!!bench.doing && bench.doing !== 'prove' && bench.doing !== 'adopt'} health={health} leaving={leaving} onGo={(v) => go(v as View)} onDo={(d) => { if (d === 'adopt') void bench.adoptAll(); }} onClose={leave} />;
  return <div className={`app ${dark ? 'dark' : 'light'}`} data-page={place.page} data-guide={here && !leaving}>
    <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to content</a>
    {place.page === 'work' ? <>
      <header className="top"><Logo onClick={home} />{work && <Steps view={view} bench={bench} request={!!work.before} go={go} />}<div className="top-end"><Theme dark={dark} flip={flip} /></div></header>
      <div className="desk"><main id="main" tabIndex={-1}>{!work ? <section className="panel nothing"><h1>This work is not in this browser</h1><p>It may have been deleted, or it was made on another device.</p><button type="button" className="btn solid" onClick={home}>Go home</button></section> : <>
        <div className="title"><input className="name" aria-label="Name of this work" value={work.name} onChange={(e) => change(work.id, { name: e.target.value })} /><h1 id="title" tabIndex={-1}>{TITLES[view]}</h1></div>
        {bench.doing === 'explore' && bench.outline && <div className="progress" role="progressbar" aria-label="Functions run" aria-valuemin={0} aria-valuemax={bench.outline.functions.length} aria-valuenow={bench.done}><i style={{ width: `${(100 * bench.done) / Math.max(1, bench.outline.functions.length)}%` }} /></div>}
        {stage === 'failed' ? <section className="panel nothing"><h2>Python could not start</h2><p>{engineReason()} Reload the page, or try a current version of Chrome, Edge, Firefox or Safari.</p><button type="button" className="btn solid" onClick={() => location.reload()}>Reload</button></section> : !bench.outline ? (bench.error ? <p className="alert"><Icon name="warn" />{bench.error}</p> : <div className="loading" role="status"><i />{LOADING[stage]}</div>) : <>{bench.error && <p className="alert" role="alert"><Icon name="warn" />{bench.error}</p>}{full && <p className="alert calm"><Icon name="warn" />This browser has no more room for saved work. Download what you need, or delete old work on the home page.</p>}<View key={view + (view === 'function' || view === 'questions' ? place.item ?? '' : '')} bench={bench} work={work.note?.startsWith('sample:') ? { ...work, note: work.before ? 'Tidy up the rate code' : undefined } : work} id={place.item} health={health} go={go} look={look} /></>}</>}
        <Footer onPage={help} onHome={home} /></main>{guide}</div></>
    : place.page === 'help' ? <><header className="top"><Logo onClick={home} /><div className="top-end"><Theme dark={dark} flip={flip} /></div></header><main id="main" tabIndex={-1}><Info topic={place.topic} onPage={help} onSample={(n) => void sample(n)} health={health} /></main><Footer big onPage={help} onHome={home} /></>
    : <><Home dark={dark} flip={flip} work={works} onSample={(n) => void sample(n)} onOpen={begin} onReopen={(w) => move(`/work/${w.id}/${w.before ? 'changes' : 'map'}`)} onDelete={(id) => setWorks((l) => l.filter((w) => w.id !== id))} onPage={help} />{problem && <p className="alert toast" role="alert"><Icon name="warn" />{problem}</p>}<Footer big onPage={help} onHome={home} />{here && <div className="floating">{guide}</div>}</>}
    {!here && place.page !== 'help' && <button type="button" className="call" ref={call} onClick={come} aria-label="Call the companion"><span className="orb" aria-hidden="true">{Array.from({ length: 26 }, (_, i) => <i key={i} style={{ ['--i' as string]: i }} />)}</span></button>}
    {flight && <Flight from={flight.from} to={flight.to} onDone={() => setFlight(null)} />}
  </div>;
}
