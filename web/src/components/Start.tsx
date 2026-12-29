import { useState } from 'react';
import type { ViewProps } from '../App.tsx';
import { many } from '../lib/bench.ts';
import { Icon } from './ui.tsx';

const KEY = 'testpilot-steps-hidden';
/** The first visit: what to do here, in order. The steps tick themselves off. */
export function Start({ bench, work, go }: Pick<ViewProps, 'bench' | 'work' | 'go'>) {
  const [off, setOff] = useState(() => { try { return localStorage.getItem(KEY) === '1'; } catch { return false; } });
  if (off || bench.doing === 'read' || bench.doing === 'explore' || !Object.keys(bench.explored).length) return null;
  const asked = Object.values(bench.explored).flatMap((e) => e.findings).filter((f) => f.asks).length, answered = asked - bench.summary.waiting, proved = Object.keys(bench.strengths).length > 0;
  const steps: { done: boolean; name: string; why: string; button: string; view: 'changes' | 'questions' | 'strength' | 'ship' }[] = [
    ...(work.before ? [{ done: false, name: 'See what changed', why: 'The old and the new code, side by side.', button: 'Open changes', view: 'changes' as const }] : []),
    { done: asked > 0 && !bench.summary.waiting, name: 'Say what is right', why: asked ? `${answered} of ${many(asked, 'question')} answered. No code knowledge needed.` : 'Nothing looked odd here.', button: answered ? 'Go on' : 'Start', view: 'questions' },
    { done: proved, name: 'Check the strength', why: 'See whether the tests would notice a mistake.', button: 'Check', view: 'strength' },
    { done: false, name: 'Take the result', why: 'A test file, or a report in plain words.', button: 'Open tests', view: 'ship' }];
  const next = steps.findIndex((s) => !s.done);
  return <section className="panel start" aria-label="What to do here"><header><h2>What to do here</h2><button type="button" className="round" aria-label="Hide these steps" onClick={() => { setOff(true); try { localStorage.setItem(KEY, '1'); } catch { /* not allowed here */ } }}><Icon name="close" /></button></header>
    <ol>{steps.map((s, i) => <li key={s.name} data-done={s.done} data-next={i === next}><span className="tick" aria-hidden="true">{s.done ? <Icon name="check" size={15} /> : i + 1}</span><div><strong>{s.name}</strong>{s.done && <span className="hidden">Done</span>}<p>{s.why}</p></div><button type="button" className={`btn small${i === next ? ' solid' : ''}`} onClick={() => go(s.view)}>{s.button}</button></li>)}</ol></section>;
}
