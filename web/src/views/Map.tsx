import type { ViewProps } from '../App.tsx';
import { all, many } from '../lib/bench.ts';
import { Start } from '../components/Start.tsx';
import { Icon } from '../components/ui.tsx';

/** Every function, most important first. */
export function MapView({ bench, work, go }: ViewProps) {
  const { outline, explored, summary, doing } = bench, rows = outline?.functions ?? [], done = Object.values(explored).filter((e) => !e.problem), tried = done.reduce((n, e) => n + e.tried, 0), found = all(bench);
  const paths = [...new Set(rows.map((f) => f.path))];
  return <>
    <div className="lead-line"><p>{doing === 'explore' || doing === 'read' ? <>Running your code. {many(tried, 'call')} so far.</> : <>I ran your code <strong>{many(tried, 'time')}</strong>. {summary.waiting ? <><strong>{many(summary.waiting, 'result')}</strong> {summary.waiting === 1 ? 'needs' : 'need'} your judgment.</> : summary.bugs ? <>You found <strong>{many(summary.bugs, 'bug')}</strong>.</> : tried ? 'Every result is settled.' : 'Nothing could be run yet.'}</>}</p>
      {!doing && tried > 0 && (summary.waiting > 0 ? <button type="button" className="btn solid" onClick={() => go('questions')}>Answer the questions<Icon name="next" /></button> : <button type="button" className="btn solid" onClick={() => go('strength')}>Check the strength<Icon name="next" /></button>)}</div>
    <Start bench={bench} work={work} go={go} />
    {outline?.errors.map((e) => <p key={e.path} className="alert"><Icon name="warn" /><span><strong>{e.path}</strong> {e.why}</span></p>)}
    {outline && !rows.length && !outline.errors.length && <section className="panel nothing"><h2>No functions to test</h2><p>TestPilot looks for functions and methods. This code has none, or they are all private.</p></section>}
    {rows.length > 0 && <div className="panel list-panel"><table className="functions"><caption className="hidden">Functions, the riskiest first</caption>
      <thead><tr><th scope="col">Risk</th><th scope="col">Function</th><th scope="col" className="num">Calls</th><th scope="col" className="num">Lines run</th><th scope="col">State</th></tr></thead>
      <tbody>{rows.map((f) => { const e = explored[f.id], asks = found.filter((x) => x.function === f.id && x.asks && !x.answer).length, bugs = found.filter((x) => x.function === f.id && x.answer === 'no').length; return <tr key={f.id} data-off={!!e?.problem}>
        <td><span className="risk" data-level={f.risk.level} title={`${f.risk.score} out of 100`}><i style={{ height: `${f.risk.score}%` }} /><span className="hidden">{f.risk.level} risk, {f.risk.score} out of 100</span></span></td>
        <td><button type="button" className="fn" onClick={() => go('function', f.id)}>{f.name}</button><span className="why">{e?.problem ? e.problem : f.risk.reasons.slice(0, 3).join(', ') || 'A simple function'}</span>{paths.length > 1 && <span className="path">{f.path}</span>}</td>
        <td className="num">{e && !e.problem ? e.tried : ''}</td><td className="num">{e && !e.problem ? `${Math.round(e.coverage * 100)}%` : ''}</td>
        <td>{!e ? <span className="state">{doing ? 'Waiting' : ''}</span> : e.problem ? <span className="state">Skipped</span> : asks ? <span className="state ask">{many(asks, 'question')}</span> : bugs ? <span className="state bad">{many(bugs, 'bug')}</span> : <span className="state good">Settled</span>}</td></tr>; })}</tbody></table></div>}
    <p className="fine">Risk adds up the decisions in the code, who uses it, what it handles, and whether it changed. It is a guide for where to look, not a measure of quality.</p>
  </>;
}
