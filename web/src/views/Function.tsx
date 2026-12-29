import { useEffect, useMemo, useState } from 'react';
import type { ViewProps } from '../App.tsx';
import { Code } from '../components/Code.tsx';
import { Envelope } from '../components/Envelope.tsx';
import { Fix } from '../components/Fix.tsx';
import { Result, State } from '../components/Result.tsx';
import { Icon } from '../components/ui.tsx';
import { FREE_PLAN, post, type Idea } from '../lib/api.ts';
import { ask } from '../lib/engine.ts';
import { many } from '../lib/bench.ts';
import type { Envelope as Picture } from '../lib/types.ts';

/** One function: its code, a picture of its behavior, and its examples. */
export function FunctionView({ bench, work, id, go, health }: ViewProps) {
  const fn = bench.outline?.functions.find((f) => f.id === id), e = id ? bench.explored[id] : undefined;
  const [picture, setPicture] = useState<Picture | null>(null), [text, setText] = useState(''), [problem, setProblem] = useState(''), [editing, setEditing] = useState(false), [busy, setBusy] = useState(false), [said, setSaid] = useState('');
  const ready = !!e && !e.problem && !bench.doing;
  useEffect(() => { setPicture(null); if (!ready || !id) return; let on = true; void ask<Picture | null>('envelope', { id }).then((x) => { if (on) setPicture(x); }, () => {}); return () => { on = false; }; }, [ready, id, bench.version]);
  const marks = useMemo(() => (e ? { lines: e.lines, seen: e.seen } : undefined), [e?.lines, e?.seen]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!fn) return bench.doing ? null : <section className="panel nothing"><h2>That function is not here</h2><p>It may have been renamed or removed.</p><button type="button" className="btn" onClick={() => go('map')}>Back to the map</button></section>;
  const first = e?.findings.find((f) => !f.doubts.length)?.call ?? `${fn.name}()`;
  async function ideas() {
    if (!fn || !e) return; setBusy(true); setSaid('');
    try { const r = await post<{ ideas: Idea[] }>('ideas', { source: fn.source, name: fn.name, context: work.files[fn.path].slice(0, 12_000), tried: e.findings.map((f) => f.call.slice(0, 300)).slice(0, 40) }), n = r.ideas.length ? await bench.consider(fn.id, r.ideas) : 0; setSaid(n ? `The AI added ${many(n, 'call')} worth a look. ${n === 1 ? 'It was' : 'They were'} run like all the others.` : 'The AI found nothing that goes against the description.'); }
    catch (x) { setSaid(x instanceof Error ? x.message : 'The AI did not answer.'); } finally { setBusy(false); }
  }
  return <>
    <div className="fn-head"><button type="button" className="link back" onClick={() => go('map')}><Icon name="back" />All functions</button><h2 className="mono">{fn.name}</h2>{fn.doc && <p className="doc">{fn.doc.split('\n\n')[0]}</p>}
      {e && !e.problem && <p className="soft">{many(e.tried, 'call')}, {many(e.paths, 'way')} through the code, {Math.round(e.coverage * 100)}% of its lines ran.</p>}</div>
    {e?.problem && <p className="alert calm"><Icon name="skip" /><span><strong>{e.problem}</strong> {e.tip}</span></p>}
    {editing ? <Fix fn={fn} bench={bench} health={health} context={work.files[fn.path]} onClose={() => setEditing(false)} onKept={() => setEditing(false)} />
      : <div className={`pair${picture ? '' : ' single'}`}><section className="panel code-panel"><header><h2>Code</h2><button type="button" className="btn quiet small" onClick={() => setEditing(true)} disabled={!!bench.doing}><Icon name="edit" size={16} />Change it</button></header><Code value={fn.source} first={fn.line} marks={marks} label={`Code of ${fn.name}`} />{marks && <p className="fine key"><span><i className="ran yes" />ran</span><span><i className="ran no" />never ran</span></p>}</section>
        {picture && <Envelope data={picture} name={fn.name} />}</div>}
    {e && !e.problem && <section className="panel examples"><header><h2>Examples</h2>{health.ai && <button type="button" className="btn quiet small" disabled={busy} onClick={() => void ideas()}><Icon name="spark" size={16} />{busy ? 'Reading the description' : 'Look for more with AI'}</button>}</header>
      {said && <p className="note" role="status">{said}</p>}
      <ul>{e.findings.map((f) => <li key={f.id}><div><Result call={f.call} outcome={f.outcome} />{f.answer === 'no' ? <p className="soft">It should {f.expected.startsWith('raises ') ? f.expected.replace('raises', 'raise') : `give ${f.expected}`}.</p> : f.doubts[0] && <p className="soft">{f.doubts[0].why}</p>}</div>{f.asks && !f.answer ? <button type="button" className="btn small" onClick={() => go('questions', f.id)}>Decide</button> : <State f={f} />}</li>)}</ul>
      <form className="try" onSubmit={(x) => { x.preventDefault(); void bench.tryCall(fn.id, text).then((p) => { setProblem(p); if (!p) setText(''); }, (y: Error) => setProblem(y.message)); }}><label htmlFor="try">Try a call of your own</label><div className="row"><input id="try" type="text" className="mono" value={text} onChange={(x) => setText(x.target.value)} placeholder={first.length < 60 ? first : `${fn.name}(...)`} autoComplete="off" spellCheck={false} aria-describedby={problem ? 'try-problem' : undefined} /><button className="btn" disabled={!text.trim()}><Icon name="play" size={16} />Run</button></div>{problem && <p id="try-problem" className="alert" role="alert"><Icon name="warn" />{problem}</p>}</form>
      {health.ai && health.free && <p className="fine">The AI button sends this file to {health.model}. {FREE_PLAN}</p>}</section>}
  </>;
}
