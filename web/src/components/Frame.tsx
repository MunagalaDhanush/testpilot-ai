import type { Bench } from '../lib/bench.ts';
import { OWNER, years } from '../lib/owner.ts';
import type { View } from '../lib/types.ts';
import { Icon, Mark } from './ui.tsx';

export const Logo = ({ onClick }: { onClick(): void }) => <button type="button" className="logo" onClick={onClick} aria-label="TestPilot, home"><Mark /><span>TestPilot</span></button>;
export const Theme = ({ dark, flip }: { dark: boolean; flip(): void }) => <button type="button" className="round glow" onClick={flip} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}><Icon name={dark ? 'moon' : 'sun'} size={20} /></button>;

export function Steps({ view, bench, request, go }: { view: View; bench: Bench; request: boolean; go(v: View): void }) {
  const steps: { id: View; name: string; count?: number }[] = [{ id: 'map', name: 'Overview' }, ...(request ? [{ id: 'changes' as const, name: 'Changes', count: bench.changes?.filter((c) => c.state === 'different').length }] : []), { id: 'questions', name: 'Questions', count: bench.summary.waiting }, { id: 'strength', name: 'Strength' }, { id: 'ship', name: 'Tests' }];
  const now = view === 'function' ? 'map' : view;
  return <nav className="steps" aria-label="Steps"><ol>{steps.map((s) => <li key={s.id}><button type="button" aria-current={s.id === now ? 'step' : undefined} onClick={() => go(s.id)}><Icon name={s.id} size={19} /><span>{s.name}</span>{!!s.count && <em aria-label={`${s.count} ${s.id === 'questions' ? 'open' : 'different'}`}>{s.count}</em>}</button></li>)}</ol></nav>;
}

const PAGES = [['guide', 'How to use it'], ['work', 'At work'], ['faq', 'Questions and answers'], ['accuracy', 'Accuracy and limits'], ['privacy', 'Privacy'], ['terms', 'Terms'], ['notices', 'Open-source notices']] as const;
export function Footer({ big, onPage, onHome }: { big?: boolean; onPage(p: string): void; onHome(): void }) {
  const links = PAGES.map(([id, name]) => <li key={id}><button type="button" onClick={() => onPage(id)}>{name}</button></li>), mine = <><p>© {years()} {OWNER.name}. All rights reserved.</p><p>Designed by {OWNER.name}</p></>;
  if (!big) return <footer className="foot"><div className="foot-end">{mine}<ul>{links}</ul></div></footer>;
  return <footer className="foot big"><div className="foot-top"><div><Logo onClick={onHome} /><p>Know what your code does before your users do.</p></div><div><h2>TestPilot</h2><ul>{links}</ul></div><div><h2>Contact</h2><ul><li><a href={`mailto:${OWNER.email}?subject=TestPilot`}>{OWNER.email}</a></li><li><a href={OWNER.linkedin} target="_blank" rel="noreferrer">LinkedIn</a></li><li><a href={OWNER.source} target="_blank" rel="noreferrer">Source on GitHub</a></li><li><a href={OWNER.website} target="_blank" rel="noreferrer">Portfolio</a></li></ul></div></div><div className="foot-end">{mine}</div></footer>;
}
