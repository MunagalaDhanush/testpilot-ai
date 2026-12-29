import { useEffect, useState } from 'react';
import type { ViewProps } from '../App.tsx';
import { Icon } from '../components/ui.tsx';
import { Result } from '../components/Result.tsx';
import { all, many } from '../lib/bench.ts';

/** Plant small bugs and see which ones the examples catch. */
export function StrengthView({ bench, go }: ViewProps) {
  const rows = Object.values(bench.strengths), caught = rows.reduce((n, s) => n + s.caught, 0), missed = rows.reduce((n, s) => n + s.missed, 0), harmless = rows.reduce((n, s) => n + s.harmless, 0), counted = caught + missed;
  const [at, setAt] = useState<string | null>(null), testable = bench.outline?.functions.filter((f) => bench.explored[f.id]?.problem === null) ?? [], running = bench.doing === 'prove';
  useEffect(() => { if (!rows.length && !bench.doing && testable.length) void bench.prove(); }, [bench.doing, testable.length]); // eslint-disable-line react-hooks/exhaustive-deps
  const plants = rows.flatMap((s) => s.plants), chosen = plants.find((p) => p.id === at) ?? plants.find((p) => p.state === 'missed') ?? plants[0], by = chosen && all(bench).find((f) => f.id === chosen.by), name = (id: string) => bench.outline?.functions.find((f) => f.id === id)?.name ?? id;
  if (!testable.length) return <section className="panel nothing"><h2>{bench.doing ? 'Still running your code' : 'There is nothing to check yet'}</h2><p>{bench.doing ? 'The bugs are planted after every function has run.' : 'None of the functions could run on their own.'}</p></section>;
  return <>
    <section className="strength-top"><p className="score" aria-live="polite"><strong>{caught}</strong><span>of {counted || '…'} planted bugs caught</span></p>
      <div><p>TestPilot changed your code in {many(plants.length, 'small way')}, one at a time, and ran the examples again. {harmless > 0 && `${many(harmless, 'change')} made no difference for any input tried, so ${harmless === 1 ? 'it is' : 'they are'} not counted.`} {bench.summary.waiting > 0 && `The count includes ${many(bench.summary.waiting, 'result')} that you have not confirmed yet.`}</p>
        {missed > 0 && !running ? <button type="button" className="btn solid" disabled={!!bench.doing} onClick={() => void bench.adoptAll()}><Icon name="plus" />{bench.doing === 'adopt' ? 'Adding' : missed === 1 ? 'Add the example that catches the last one' : `Add the examples that catch the other ${missed}`}</button> : !running && counted > 0 && <button type="button" className="btn solid" onClick={() => go('ship')}>See the test file<Icon name="next" /></button>}</div></section>
    <div className="pair strength-pair"><section className="panel plants" aria-label="Planted bugs">{testable.map((f) => { const s = bench.strengths[f.id]; return <div key={f.id} className="plant-row"><h3 className="mono">{f.name}</h3><div className="cells">{s ? s.plants.map((p, i) => <button key={p.id} type="button" data-state={p.state} aria-pressed={p.id === chosen?.id} style={{ animationDelay: `${Math.min(i, 30) * 22}ms` }} aria-label={`Line ${p.line}: ${p.what}. ${p.state === 'caught' ? 'Caught' : p.state === 'missed' ? 'Missed' : 'No difference'}`} onClick={() => setAt(p.id)} />) : running ? <span className="fine">Waiting</span> : <span className="fine">Nothing to change here</span>}</div></div>; })}
      <p className="key fine"><span><i data-state="caught" />caught</span><span><i data-state="missed" />missed</span><span><i data-state="harmless" />no difference</span></p></section>
      {chosen && <section className="panel plant" aria-live="polite"><h2>{chosen.state === 'caught' ? 'Caught' : chosen.state === 'missed' ? 'Missed' : 'No difference'}</h2><p>In <span className="mono">{name(chosen.id.split('#')[0])}</span>, line {chosen.line}, the planted bug {chosen.what}.</p>
        <pre className="diff" tabIndex={0} aria-label="The planted bug"><span data-kind="old"><b aria-label="your code">-</b>{chosen.before}{'\n'}</span><span data-kind="new"><b aria-label="planted bug">+</b>{chosen.after === '(removed)' ? 'pass' : chosen.after}{'\n'}</span></pre>
        {chosen.state === 'caught' ? <p className="soft">{by ? <>Noticed by <code>{by.call}</code></> : `${chosen.by}.`}</p> : chosen.cure ? <><p>This call would notice it:</p><Result call={chosen.cure.call} outcome={chosen.cure.outcome} /><button type="button" className="btn small" disabled={!!bench.doing} onClick={() => void bench.adopt(chosen.id.split('#')[0], chosen.id)}><Icon name="plus" size={16} />Add this example</button></> : <p className="soft">No input tried gives another result, so this change may not matter.</p>}</section>}</div>
  </>;
}
