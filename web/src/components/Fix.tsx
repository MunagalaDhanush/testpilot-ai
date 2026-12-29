import { useState } from 'react';
import type { Bench } from '../lib/bench.ts';
import { FREE_PLAN, post, type Health } from '../lib/api.ts';
import type { Finding, FixTry, Fn } from '../lib/types.ts';
import { Code } from './Code.tsx';
import { Icon } from './ui.tsx';

const settled = (f: Finding) => f.answer !== 'skip' && (f.answer !== null || !f.asks) && f.outcome.how !== 'stopped';

/** Change a function, by hand or with AI, and see at once which examples pass. */
export function Fix({ fn, bench, health, context, onClose, onKept }: { fn: Fn; bench: Bench; health: Health; context: string; onClose(): void; onKept(): void }) {
  const [source, setSource] = useState(fn.source), [result, setResult] = useState<FixTry | null>(null), [note, setNote] = useState(''), [problem, setProblem] = useState(''), [busy, setBusy] = useState('');
  const findings = bench.explored[fn.id]?.findings ?? [], wrong = findings.filter((f) => f.answer === 'no');
  const dedent = (s: string) => { const pad = /^ */.exec(s)![0].length; return s.split('\n').map((l) => l.slice(Math.min(pad, l.length - l.trimStart().length))).join('\n'); };
  async function check(text = source) {
    setBusy('check'); setProblem('');
    try { const r = await bench.tryFix(fn.id, dedent(text)); if (r.error) { setProblem(r.error); setResult(null); } else setResult(r); return r; }
    catch (e) { setProblem(e instanceof Error ? e.message : 'That could not be run.'); setResult(null); return null; } finally { setBusy(''); }
  }
  async function byAi() {
    setBusy('ai'); setProblem(''); setNote('');
    const row = (f: Finding) => ({ call: f.call, now: `${f.outcome.how === 'raised' ? 'raises ' : ''}${f.outcome.text}`.slice(0, 1400), want: (f.answer === 'no' ? f.expected : `${f.outcome.how === 'raised' ? 'raises ' : ''}${f.outcome.text}`).slice(0, 1400) });
    const body = { source: dedent(fn.source), context: context.slice(0, 12_000), wrong: wrong.slice(0, 12).map(row), keep: findings.filter((f) => settled(f) && f.answer !== 'no').slice(0, 30).map(row) };
    try {
      let last = '';
      // Two tries. The second one sees what was wrong with the first.
      for (let n = 0; n < 2; n++) {
        const said = await post<{ source: string; note: string }>('fix', { ...body, last_try: last }), r = await bench.tryFix(fn.id, said.source);
        setSource(said.source); setNote(said.note);
        if (r.error) { setProblem(r.error); last = said.source; continue; }
        setResult(r); setProblem('');
        if (r.ok) break;
        last = `${said.source}\n\nThese still fail: ${r.rows!.filter((x) => !x.passes).map((x) => `${x.call} now gives ${x.now.text}, wanted ${x.expected}`).join('; ')}`.slice(0, 11_000);
      }
    } catch (e) { setProblem(e instanceof Error ? e.message : 'The AI did not answer.'); } finally { setBusy(''); }
  }
  const failing = result?.rows?.filter((r) => !r.passes) ?? [];
  return <section className="panel fix" aria-label={`Change ${fn.name}`}>
    <header><h2>Change {fn.name}</h2><button type="button" className="round" aria-label="Close without changing" onClick={onClose}><Icon name="close" /></button></header>
    <Code value={source} label={`New version of ${fn.name}`} onChange={(v) => { setSource(v); setResult(null); }} />
    {note && <p className="note">{note} <span className="fine">Suggested by AI. The results below come from running it.</span></p>}
    <div className="row"><button type="button" className="btn solid" disabled={!!busy} onClick={() => void check()}>{busy === 'check' ? 'Running' : 'Run the examples'}</button>{health.ai && wrong.length > 0 && <button type="button" className="btn" disabled={!!busy} onClick={() => void byAi()}><Icon name="spark" />{busy === 'ai' ? 'Writing and testing a fix' : 'Suggest a fix with AI'}</button>}</div>
    {health.ai && health.free && wrong.length > 0 && <p className="fine">The AI button sends this function and its examples to {health.model}. {FREE_PLAN}</p>}
    <div aria-live="polite">{problem && <p className="alert"><Icon name="warn" />{problem}</p>}
      {result?.rows && (result.rows.length === 0 ? <p>There are no settled examples for this function yet.</p> : <><p className={`verdict ${result.ok ? 'good' : 'bad'}`}><Icon name={result.ok ? 'check' : 'warn'} />{result.ok ? `All ${result.rows.length} examples pass.` : `${failing.length} of ${result.rows.length} examples fail.`}</p>
        {failing.length > 0 && <ul className="fails">{failing.slice(0, 6).map((r) => <li key={r.id}><code>{r.call}</code> gives <code>{r.now.text}</code>, not <code>{r.expected.replace(/^raises /, 'an error: ')}</code></li>)}</ul>}</>)}</div>
    {result?.file && <div className="row"><button type="button" className={`btn ${result.ok ? 'solid' : ''}`} onClick={() => void bench.replace(result.path!, result.file!).then((e) => (e ? setProblem(e) : onKept()))}>Keep this version</button><span className="fine">Everything runs again with the new code. Your answers stay.</span></div>}
  </section>;
}
