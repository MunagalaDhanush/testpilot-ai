import { useEffect, useRef, useState } from 'react';
import type { ViewProps } from '../App.tsx';
import { Code } from '../components/Code.tsx';
import { Fix } from '../components/Fix.tsx';
import { Result } from '../components/Result.tsx';
import { Icon } from '../components/ui.tsx';
import { ask } from '../lib/engine.ts';
import { all, many } from '../lib/bench.ts';

/** One result at a time: is this right? */
export function QuestionsView({ bench, work, id, go, health, look }: ViewProps) {
  const list = all(bench).filter((f) => f.asks).sort((a, b) => b.weight - a.weight || a.call.localeCompare(b.call)), order = useRef<string[]>([]);
  // The order must not jump while someone is answering.
  for (const f of list) if (!order.current.includes(f.id)) order.current.push(f.id);
  const rows = order.current.map((x) => list.find((f) => f.id === x)).filter((f) => !!f), waiting = rows.filter((f) => !f.answer);
  const [at, setAt] = useState<string | null>(id ?? null), [saying, setSaying] = useState(false), [right, setRight] = useState(''), [problem, setProblem] = useState(''), [fixing, setFixing] = useState(false), field = useRef<HTMLInputElement>(null), card = useRef<HTMLHeadingElement>(null);
  const f = rows.find((x) => x.id === at) ?? waiting[0] ?? null, fn = f && bench.outline?.functions.find((x) => x.id === f.function);
  const [copied, setCopied] = useState(''), [letter, setLetter] = useState('');
  const share = async () => { const text = await ask<string>('message', { finding: f!.id }).catch(() => ''); if (!text) return; try { await navigator.clipboard.writeText(text); setCopied(f!.id); setLetter(''); } catch { setLetter(text); } };
  const show = (x: string | null) => { setAt(x); setSaying(false); setRight(''); setProblem(''); setFixing(false); requestAnimationFrame(() => card.current?.focus({ preventScroll: true })); };
  const nextOne = (from: string) => { const i = rows.findIndex((x) => x.id === from); return [...rows.slice(i + 1), ...rows.slice(0, i)].find((x) => !x.answer)?.id ?? null; };
  async function answer(a: 'yes' | 'no' | 'skip' | null, expected = '') {
    if (!f) return; const p = await bench.answer(f, a, expected).catch((e: Error) => e.message);
    if (p) { setProblem(p); field.current?.focus(); return; }
    if (a === null) { show(f.id); return; }
    if (a === 'no') { setAt(f.id); setSaying(false); setProblem(''); return; }
    show(nextOne(f.id));
  }
  const say = () => { setAt(f!.id); setSaying(true); setRight(f!.doubts.find((d) => d.expected)?.expected ?? ''); setTimeout(() => field.current?.focus(), 30); };
  useEffect(() => {
    const k = (e: KeyboardEvent) => { const el = e.target as HTMLElement; if (e.metaKey || e.ctrlKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(el.tagName) || el.isContentEditable || !f || f.answer || saying || document.querySelector('dialog[open]')) return; if (e.key === 'y') { e.preventDefault(); void answer('yes'); } if (e.key === 'n') { e.preventDefault(); say(); } if (e.key === 's') { e.preventDefault(); void answer('skip'); } };
    addEventListener('keydown', k); return () => removeEventListener('keydown', k);
  });
  useEffect(() => { look(f?.id ?? null, f?.function); }, [f?.id, f?.function, look]);
  if (!rows.length) return <section className="panel nothing"><h2>{bench.doing ? 'Still running your code' : 'Nothing looked odd'}</h2><p>{bench.doing ? 'Questions show up here as soon as a result looks odd.' : 'Every result fits what the names and descriptions say. The examples are ready to become tests.'}</p>{!bench.doing && <button type="button" className="btn solid" onClick={() => go('strength')}>Check the strength</button>}</section>;
  const guesses = [...new Set(['raises ValueError', ...(f?.doubts.map((d) => d.expected).filter(Boolean) ?? []), ...(f && /^-/.test(f.outcome.text) ? ['0.0'] : [])])].filter((g) => g !== right);
  return <div className="ask-layout">
    <nav className="dots" aria-label="Questions"><p><strong>{rows.length - waiting.length}</strong> of {rows.length} answered</p><ol>{rows.map((x, i) => <li key={x.id}><button type="button" data-answer={x.answer ?? 'open'} aria-current={x.id === f?.id || undefined} onClick={() => show(x.id)}><span className="hidden">Question {i + 1}, {x.answer === 'yes' ? 'confirmed' : x.answer === 'no' ? 'marked wrong' : x.answer === 'skip' ? 'skipped' : 'open'}: </span><span>{x.call.split('(')[0]}</span></button></li>)}</ol></nav>
    {!f ? <section className="panel nothing"><Icon name="check" size={34} /><h2>All answered</h2><p>You confirmed {many(rows.filter((x) => x.answer === 'yes').length, 'result')} and found {many(rows.filter((x) => x.answer === 'no').length, 'bug')}.</p><button type="button" className="btn solid" onClick={() => go('strength')}>Check the strength<Icon name="next" /></button></section>
      : <article className="panel question" key={f.id}>
        <h2 ref={card} tabIndex={-1}>{f.answer === 'no' ? 'You marked this as wrong' : f.answer === 'yes' ? 'You confirmed this' : f.answer === 'skip' ? 'You skipped this' : 'Is this right?'}</h2>
        <Result call={f.call} outcome={f.outcome} big />
        {f.outcome.printed && <p className="soft">It prints <code>{f.outcome.printed.trim()}</code></p>}
        <ul className="reasons">{f.doubts.filter((d) => d.weight >= 40).slice(0, 3).map((d) => <li key={d.rule}>{d.why}{d.quote && <q>{d.quote}</q>}{d.rule === 'meaning' && <span className="fine">Suggested by AI, from the description.</span>}</li>)}</ul>
        {!f.answer && !saying && <div className="row choices"><button type="button" className="btn solid yes" onClick={() => void answer('yes')}><Icon name="check" />Yes, that is right<kbd>Y</kbd></button><button type="button" className="btn no" onClick={say}><Icon name="close" />No, it is wrong<kbd>N</kbd></button><button type="button" className="btn quiet" onClick={() => void answer('skip')}>Not sure<kbd>S</kbd></button></div>}
        {!f.answer && !saying && <div className="colleague"><button type="button" className="link" onClick={() => void share()}><Icon name="send" size={17} />Ask a colleague</button><span className="fine" role="status">{copied === f.id ? 'Copied in plain words. Paste it into an email or a chat.' : 'Copies this question without any code.'}</span>{letter && <textarea className="grow" readOnly rows={8} aria-label="The question in plain words" value={letter} onFocus={(e) => e.target.select()} />}</div>}
        {saying && <form className="right" onSubmit={(e) => { e.preventDefault(); void answer('no', right); }}><label htmlFor="right">What should it be?</label><div className="row"><input id="right" ref={field} type="text" className="mono" value={right} onChange={(e) => { setRight(e.target.value); setProblem(''); }} placeholder="0.0, or raises ValueError" autoComplete="off" spellCheck={false} aria-describedby={problem ? 'right-problem' : undefined} /><button className="btn solid" disabled={!right.trim()}>Save</button><button type="button" className="btn quiet" onClick={() => setSaying(false)}>Back</button></div>
          {guesses.length > 0 && <div className="row guesses"><span className="fine">Common answers</span>{guesses.map((g) => <button key={g} type="button" className="btn quiet small mono" onClick={() => { setRight(g); setProblem(''); }}>{g}</button>)}</div>}{problem && <p id="right-problem" className="alert" role="alert"><Icon name="warn" />{problem}</p>}</form>}
        {f.answer && !fixing && <div className="after">{f.answer === 'no' ? <p>It should {f.expected.startsWith('raises ') ? <>raise <code>{f.expected.replace('raises ', '')}</code></> : <>give <code>{f.expected}</code></>}. A test for this will fail until the code is fixed.</p> : f.answer === 'yes' ? <p>This becomes a test, so nobody can change it by accident.</p> : <p>Skipped results do not become tests.</p>}
          <div className="row">{f.answer === 'no' && <button type="button" className="btn solid" onClick={() => setFixing(true)}><Icon name="edit" />Fix the code</button>}{nextOne(f.id) ? <button type="button" className={`btn ${f.answer === 'no' ? '' : 'solid'}`} onClick={() => show(nextOne(f.id))}>Next question</button> : <button type="button" className="btn" onClick={() => go('strength')}>Check the strength</button>}<button type="button" className="btn quiet" onClick={() => void answer(null)}>Change my answer</button></div></div>}
        {fixing && fn && <Fix fn={fn} bench={bench} health={health} context={work.files[fn.path]} onClose={() => setFixing(false)} onKept={() => setFixing(false)} />}
        {fn && !fixing && <><Code value={fn.source} first={fn.line} point={f.line || undefined} label={`Code of ${fn.name}`} /><p className="fine"><button type="button" className="link" onClick={() => go('function', fn.id)}>Everything about {fn.name}</button></p></>}
      </article>}
  </div>;
}
