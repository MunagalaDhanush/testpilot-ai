import { useEffect, useState } from 'react';
import type { ViewProps } from '../App.tsx';
import { Code } from '../components/Code.tsx';
import { CopyButton, Icon } from '../components/ui.tsx';
import { many } from '../lib/bench.ts';
import { download, fileName } from '../lib/download.ts';
import { ask } from '../lib/engine.ts';
import type { Checked } from '../lib/types.ts';

const ACTION = `name: TestPilot
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  testpilot:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      # Install your own packages here if your code needs them.
      - uses: MunagalaDhanush/testpilot-ai@main
`;
const CLI = `pip install git+https://github.com/MunagalaDhanush/testpilot-ai

testpilot check src/          # what the code does, and what looks odd
testpilot ask src/pricing.py  # answer the questions, then write the tests
testpilot pr --base main      # what this branch changed`;

/** The finished tests, and ways to use them. */
export function ShipView({ bench, work, go }: ViewProps) {
  const [files, setFiles] = useState<Record<string, string> | null>(null), [at, setAt] = useState(''), [run, setRun] = useState<Checked | null>(null), [busy, setBusy] = useState(false), [note, setNote] = useState(''), [problem, setProblem] = useState('');
  useEffect(() => { if (bench.doing) return; let on = true; setRun(null); void Promise.all([ask<Record<string, string>>('tests'), ask<string>('comment', {}, 60_000)]).then(([t, c]) => { if (on) { setFiles(t); setNote(c); } }, (e: Error) => { if (on) setProblem(e.message); }); return () => { on = false; }; }, [bench.doing, bench.version]);
  if (bench.doing || !files) return <div className="loading" role="status"><i />{problem || 'Writing the test file'}</div>;
  const names = Object.keys(files), name = names.includes(at) ? at : names[0], changed = Object.keys(work.files).filter((p) => work.files[p] !== work.first?.[p] && work.first?.[p] !== undefined);
  const check = async () => { setBusy(true); setProblem(''); try { setRun(await ask<Checked>('check', {}, 90_000)); } catch (e) { setProblem(e instanceof Error ? e.message : 'pytest could not run.'); } finally { setBusy(false); } };
  const report = async () => { try { download(fileName(work.name, 'report', 'html'), await ask<string>('report', { title: work.name }, 60_000), 'text/html'); } catch (e) { setProblem(e instanceof Error ? e.message : 'The report could not be written.'); } };
  return <>
    <div className="lead-line"><p>{names.length ? <><strong>{many(bench.summary.tests, 'example')}</strong> became tests. {bench.summary.bugs > 0 && <>{many(bench.summary.bugs, 'test')} will fail until the code is fixed.</>}</> : 'No example is settled yet.'}</p>{bench.summary.waiting > 0 && <button type="button" className="btn" onClick={() => go('questions')}>{many(bench.summary.waiting, 'question')} still open</button>}</div>
    {names.length > 0 && <section className="panel file"><header>{names.length > 1 ? <div className="tabs" role="group" aria-label="Test files">{names.map((n) => <button key={n} type="button" aria-pressed={n === name} onClick={() => setAt(n)}>{n.split('/').at(-1)}</button>)}</div> : <h2 className="mono">{name}</h2>}<div className="row"><CopyButton text={files[name]} /><button type="button" className="btn solid" onClick={() => download(name.split('/').at(-1)!, files[name], 'text/x-python')}><Icon name="down" />Download</button></div></header><Code value={files[name]} label={name} tall /></section>}
    {names.length > 0 && <section className="panel run"><header><div><h2>Run them with pytest</h2><p className="soft">The real pytest, here in your browser.</p></div><button type="button" className="btn" disabled={busy} onClick={() => void check()}><Icon name="play" size={16} />{busy ? 'Running' : run ? 'Run again' : 'Run'}</button></header>
      <div aria-live="polite">{run && (run.ran ? <><p className={`verdict ${run.failed ? 'bad' : 'good'}`}><Icon name={run.failed ? 'warn' : 'check'} />{many(run.passed, 'test')} passed{run.failed > 0 && `, ${run.failed} failed`} in {run.seconds} seconds with pytest {run.version}.</p>{run.failed > 0 && <><p className="soft">{run.failed === bench.summary.bugs ? 'These are the results you marked as wrong. They pass once the code is fixed.' : 'Some of these are not results you marked as wrong. Look at them first.'}</p><ul className="fails">{run.tests.filter((t) => !t.passed).map((t) => <li key={t.name}><code>{t.name}</code> {t.why}</li>)}</ul></>}</> : <p>{run.why}</p>)}{problem && <p className="alert"><Icon name="warn" />{problem}</p>}</div></section>}
    <section className="panel for-all"><div><h2>A report for people who do not code</h2><p className="soft">Every open decision, confirmed mistake and change, in plain sentences with room for an answer. Open it in a browser to read it, print it or save it as a PDF.</p></div><button type="button" className="btn" onClick={() => void report()}><Icon name="down" />Download the report</button></section>
    {changed.length > 0 && <section className="panel"><header><h2>Your changed code</h2></header><p className="soft">You changed the code here. Take the new version with you.</p><div className="row">{changed.map((p) => <button key={p} type="button" className="btn" onClick={() => download(p.split('/').at(-1)!, work.files[p], 'text/x-python')}><Icon name="down" />{p}</button>)}</div></section>}
    <div className="pair even"><section className="panel copyable"><header><h2>Comment for the pull request</h2><CopyButton text={note} /></header><pre tabIndex={0} aria-label="Comment for the pull request">{note}</pre></section>
      <section className="panel copyable"><header><h2>Check every pull request</h2><CopyButton text={ACTION} /></header><p className="soft">Save this as .github/workflows/testpilot.yml. It comments when behavior changes.</p><pre tabIndex={0} aria-label="GitHub workflow">{ACTION}</pre></section></div>
    <section className="panel copyable"><header><h2>Use it in your terminal</h2><CopyButton text={CLI} /></header><pre tabIndex={0} aria-label="Terminal commands">{CLI}</pre></section>
  </>;
}
