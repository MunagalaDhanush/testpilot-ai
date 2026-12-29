/** The state of one open piece of work, and everything that can be done with it. */
import { useCallback, useEffect, useRef, useState } from 'react';
import { ask, Hung } from './engine.ts';
import type { Change, Exploration, Finding, FixTry, Outline, Saved, Strength, Summary, Work } from './types.ts';

export type Bench = {
  outline: Outline | null; explored: Record<string, Exploration>; strengths: Record<string, Strength>; changes: Change[] | null; summary: Summary;
  doing: string; done: number; error: string; version: number;
  answer(f: Finding, a: 'yes' | 'no' | 'skip' | null, expected?: string): Promise<string>;
  tryCall(id: string, text: string): Promise<string>;
  consider(id: string, ideas: object[]): Promise<number>;
  prove(): Promise<void>; adoptAll(): Promise<void>; adopt(id: string, plant: string): Promise<void>;
  tryFix(id: string, source: string): Promise<FixTry>;
  replace(path: string, source: string): Promise<string>;
};
const NONE: Summary = { tests: 0, bugs: 0, waiting: 0 };
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function useBench(work: Work | null, change: (id: string, part: Partial<Work>) => void): Bench {
  const [outline, setOutline] = useState<Outline | null>(null), [explored, setExplored] = useState<Record<string, Exploration>>({}), [strengths, setStrengths] = useState<Record<string, Strength>>({}), [changes, setChanges] = useState<Change[] | null>(null);
  const [summary, setSummary] = useState<Summary>(NONE), [doing, setDoing] = useState(''), [done, setDone] = useState(0), [error, setError] = useState(''), [version, setVersion] = useState(0);
  const turn = useRef(0), now = useRef(work), again = useRef(0);
  now.current = work;
  const id = work?.id ?? null;

  const keep = useCallback(async () => { const w = now.current; if (!w) return; const [saved, s] = await Promise.all([ask<Saved>('save'), ask<Summary>('summary')]); setSummary(s); change(w.id, { saved, waiting: s.waiting }); }, [change]);

  const begin = useCallback(async (resume = false) => {
    const w = now.current, mine = ++turn.current, still = () => mine === turn.current;
    if (!resume) { setOutline(null); setExplored({}); setSummary(NONE); }
    setStrengths({}); setChanges(null); setError(''); setDone(0);
    if (!w) { setDoing(''); return; }
    let current = '';
    try {
      if (!resume) setDoing('read');
      const o = await ask<Outline>('open', { files: w.files, before: w.before, focus: w.focus, saved: w.saved, slow: w.slow });
      if (!still()) return;
      setOutline(o); setDoing('explore');
      for (const f of o.functions) {
        current = f.id;
        const e = await ask<Exploration>('explore', { id: f.id }, 12_000);
        if (!still()) return;
        setExplored((x) => ({ ...x, [f.id]: e })); setDone((n) => n + 1);
      }
      if (o.request) { current = ''; setDoing('compare'); const c = await ask<Change[]>('compare', {}, 90_000); if (!still()) return; setChanges(c); }
      setDoing(''); again.current = 0;
      await keep();
    } catch (e) {
      if (!still()) return;
      // One function that hangs must not hide the others, so skip it and start again.
      if (e instanceof Hung && current && again.current++ < 6) { change(w.id, { slow: [...w.slow, current] }); now.current = { ...w, slow: [...w.slow, current] }; void begin(true); return; }
      setDoing(''); setError(message(e));
    }
  }, [change, keep]);
  useEffect(() => { again.current = 0; void begin(); }, [id, version]); // eslint-disable-line react-hooks/exhaustive-deps

  const put = (e: Exploration) => setExplored((x) => ({ ...x, [e.id]: e }));
  return {
    outline, explored, strengths, changes, summary, doing, done, error, version,
    async answer(f, a, expected = '') {
      const r = await ask<{ error?: string; finding?: Finding }>('answer', { finding: f.id, answer: a, expected });
      if (r.error) return r.error;
      setExplored((x) => ({ ...x, [f.function]: { ...x[f.function], findings: x[f.function].findings.map((y) => (y.id === f.id ? r.finding! : y)) } }));
      await keep(); return '';
    },
    async tryCall(fid, text) { const r = await ask<{ error?: string; exploration?: Exploration }>('try', { id: fid, text }); if (r.error) return r.error; put(r.exploration!); await keep(); return ''; },
    async consider(fid, ideas) { const r = await ask<{ added: string[]; exploration: Exploration }>('consider', { id: fid, ideas }); put(r.exploration); await keep(); return r.added.length; },
    async prove() {
      if (!outline) return; const mine = turn.current; setDoing('prove'); setStrengths({});
      try { for (const f of outline.functions) { if (explored[f.id]?.problem !== null) continue; const s = await ask<Strength>('strength', { id: f.id }, 60_000); if (mine !== turn.current) return; if (s.plants.length) setStrengths((x) => ({ ...x, [f.id]: s })); } } catch (e) { setError(message(e)); } finally { if (mine === turn.current) setDoing(''); }
    },
    async adoptAll() {
      setDoing('adopt');
      try { for (const s of Object.values(strengths)) if (s.missed) { const r = await ask<{ exploration: Exploration; strength: Strength }>('adopt', { id: s.function }, 60_000); put(r.exploration); setStrengths((x) => ({ ...x, [s.function]: r.strength })); } await keep(); } catch (e) { setError(message(e)); } finally { setDoing(''); }
    },
    async adopt(fid, plant) { const r = await ask<{ exploration: Exploration; strength: Strength }>('adopt', { id: fid, plant }, 60_000); put(r.exploration); setStrengths((x) => ({ ...x, [fid]: r.strength })); await keep(); },
    tryFix: (fid, source) => ask<FixTry>('fix', { id: fid, source }),
    async replace(path, source) { const r = await ask<{ error?: string }>('update', { path, source }); if (r.error) return r.error; const w = now.current!; change(w.id, { files: { ...w.files, [path]: source }, slow: [] }); now.current = { ...w, files: { ...w.files, [path]: source }, slow: [] }; setVersion((v) => v + 1); return ''; },
  };
}
export const all = (b: Bench) => Object.values(b.explored).flatMap((e) => e.findings);
export const open = (b: Bench) => all(b).filter((f) => f.asks && !f.answer).sort((a, c) => c.weight - a.weight);
export const says = (o: { how: string }) => (o.how === 'raised' ? 'raises' : o.how === 'stopped' ? 'never finishes' : 'gives');
export const many = (n: number, one: string, more = `${one}s`) => `${n.toLocaleString('en-US')} ${n === 1 ? one : more}`;
