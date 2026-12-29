import { useState } from 'react';
import type { ViewProps } from '../App.tsx';
import { Icon } from '../components/ui.tsx';
import { many } from '../lib/bench.ts';
import type { Change, Outcome } from '../lib/types.ts';

const NAMES = { different: 'Behaves differently', same: 'No difference found', added: 'New', removed: 'Removed', unknown: 'Could not be compared' };
const Cell = ({ o }: { o: Outcome }) => <code className="out" data-how={o.how}>{o.how === 'stopped' ? 'never finishes' : o.text}</code>;

/** The old and the new version, run on the same inputs. */
export function ChangesView({ bench, work, go }: ViewProps) {
  const rows = bench.changes;
  if (!rows) return <div className="loading" role="status"><i />Running the old and the new code side by side</div>;
  const different = rows.filter((c) => c.state === 'different'), rest = rows.filter((c) => c.state !== 'different'), tried = rows.reduce((n, c) => n + c.tried, 0);
  return <>
    <div className="lead-line"><p>{different.length ? <><strong>{many(different.length, 'function')}</strong> {different.length === 1 ? 'behaves' : 'behave'} differently after this change.</> : <>No difference found in <strong>{many(tried, 'call')}</strong>.</>}</p></div>
    {(work.note || work.link) && <p className="soft">{work.note && <>The request says “{work.note}”. </>}{work.link && <a href={work.link} target="_blank" rel="noreferrer">Open it on GitHub</a>}</p>}
    {different.map((c) => <Block key={c.function} c={c} go={() => go('function', c.function)} />)}
    {rest.length > 0 && <section className="panel others"><h2>The rest</h2><ul>{rest.map((c) => <li key={c.function}><span className="mono">{c.name}</span><span className={`state ${c.state === 'same' ? 'good' : ''}`}>{NAMES[c.state]}</span><span className="soft">{c.state === 'same' ? `${many(c.tried, 'call')} compared` : c.note}</span></li>)}</ul></section>}
    <p className="fine">The same answer for every input tried is strong evidence, but not a proof.</p>
  </>;
}
function Block({ c, go }: { c: Change; go(): void }) {
  const [open, setOpen] = useState(false);
  return <section className="panel change"><header><h2 className="mono"><button type="button" className="fn" onClick={go}>{c.name}</button></h2><p className="soft">{c.changed} of {c.tried} inputs {c.changed === 1 ? 'gives' : 'give'} another answer{c.reached_by && <>. Its own code did not change, but it uses <span className="mono">{c.reached_by}</span></>}. {c.note}</p></header>
    <div className="table-wrap"><table className="versus"><thead><tr><th scope="col">Call</th><th scope="col">Before</th><th scope="col">Now</th></tr></thead><tbody>{c.differences.map((d) => <tr key={d.id}><th scope="row"><code>{d.call}</code>{d.count > 1 && <span className="fine">and {many(d.count - 1, 'similar input')}</span>}</th><td><Cell o={d.before} /></td><td><Cell o={d.after} /></td></tr>)}</tbody></table></div>
    {!c.reached_by && c.old && <><button type="button" className="link" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="changes" size={16} />{open ? 'Hide the code' : 'See what changed in the code'}</button>{open && <Diff a={c.old} b={c.new} />}</>}</section>;
}
function Diff({ a, b }: { a: string; b: string }) {
  const x = a.split('\n'), y = b.split('\n'), t = Array.from({ length: x.length + 1 }, () => new Array<number>(y.length + 1).fill(0));
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--) t[i][j] = x[i] === y[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
  const out: ['same' | 'old' | 'new', string][] = []; let i = 0, j = 0;
  while (i < x.length || j < y.length) if (i < x.length && j < y.length && x[i] === y[j]) { out.push(['same', x[i++]]); j++; } else if (i < x.length && (j >= y.length || t[i + 1][j] >= t[i][j + 1])) out.push(['old', x[i++]]); else out.push(['new', y[j++]]);
  return <pre className="diff" tabIndex={0} aria-label="Changed code">{out.map(([k, l], n) => <span key={n} data-kind={k}><b aria-label={k === 'old' ? 'removed' : k === 'new' ? 'added' : undefined}>{k === 'old' ? '-' : k === 'new' ? '+' : ' '}</b>{l}{'\n'}</span>)}</pre>;
}
