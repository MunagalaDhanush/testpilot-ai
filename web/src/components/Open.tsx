import { useRef, useState } from 'react';
import { fromGitHub } from '../lib/github.ts';
import { newId } from '../lib/store.ts';
import type { Work } from '../lib/types.ts';
import { Code } from './Code.tsx';
import { Icon } from './ui.tsx';

const START = `def discounted(price: float, percent: float) -> float:
    """Price after a percentage discount."""
    return round(price - price * percent / 100, 2)
`;
export const fresh = (x: Pick<Work, 'name' | 'from' | 'files'> & Partial<Work>): Work => ({ id: newId(), saved: { answers: {}, adopted: {} }, slow: [], changed: Date.now(), first: x.files, ...x });

/** Three ways to bring code in: a GitHub address, pasted text, or files. */
export function Open({ onOpen }: { onOpen(w: Work): void }) {
  const [kind, setKind] = useState<'github' | 'paste' | 'files'>('github'), [link, setLink] = useState(''), [code, setCode] = useState(START), [busy, setBusy] = useState(false), [problem, setProblem] = useState(''), [over, setOver] = useState(false), pick = useRef<HTMLInputElement>(null);
  async function pull() {
    setBusy(true); setProblem('');
    try { const p = await fromGitHub(link); onOpen(fresh({ ...p, from: 'request' })); } catch (e) { setProblem(e instanceof Error ? e.message : 'GitHub did not answer.'); } finally { setBusy(false); }
  }
  async function take(list: FileList | null) {
    setProblem(''); const all = [...(list ?? [])].filter((f) => f.name.endsWith('.py'));
    if (!all.length) { setProblem('Choose Python files. Their names end in .py.'); return; }
    if (all.length > 60 || all.reduce((n, f) => n + f.size, 0) > 1_500_000) { setProblem('That is a lot of code for one page. Take up to 60 files, or use the command line tool.'); return; }
    const files: Record<string, string> = {};
    for (const f of all) files[f.webkitRelativePath.split('/').slice(1).join('/') || f.name] = await f.text();
    const names = Object.keys(files); onOpen(fresh({ name: names.length === 1 ? names[0] : `${names.length} files`, from: 'files', files }));
  }
  const tab = (id: typeof kind, name: string) => <button type="button" aria-pressed={kind === id} onClick={() => { setKind(id); setProblem(''); }}>{name}</button>;
  return <div className="panel opener"><div className="tabs" role="group" aria-label="Where the code comes from">{tab('github', 'GitHub')}{tab('paste', 'Paste code')}{tab('files', 'Files')}</div>
    {kind === 'github' && <form onSubmit={(e) => { e.preventDefault(); void pull(); }}><label htmlFor="link">Address of a public pull request or Python file</label><div className="row"><input id="link" type="text" inputMode="url" value={link} onChange={(e) => { setLink(e.target.value); setProblem(''); }} placeholder="https://github.com/owner/project/pull/123" autoComplete="off" spellCheck={false} /><button className="btn solid" disabled={busy || !link.trim()}><Icon name="github" />{busy ? 'Downloading' : 'Check it'}</button></div><p className="fine">For a pull request, the old and the new code run side by side. GitHub sends the files straight to your browser.</p></form>}
    {kind === 'paste' && <form onSubmit={(e) => { e.preventDefault(); onOpen(fresh({ name: 'Pasted code', from: 'paste', files: { 'pasted.py': code } })); }}><Code value={code} label="Your Python code" onChange={setCode} /><button className="btn solid" disabled={!code.trim()}><Icon name="play" />Run it</button></form>}
    {kind === 'files' && <div className="drop" data-over={over} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); void take(e.dataTransfer.files); }}><Icon name="file" size={26} /><strong>Drop Python files here</strong><button type="button" className="btn" onClick={() => pick.current?.click()}>Choose files</button><input ref={pick} type="file" multiple accept=".py" className="hidden" aria-label="Choose Python files" onChange={(e) => { void take(e.target.files); e.target.value = ''; }} /></div>}
    {problem && <p className="alert" role="alert"><Icon name="warn" />{problem}</p>}</div>;
}
