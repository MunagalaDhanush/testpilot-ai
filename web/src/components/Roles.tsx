import { useState } from 'react';
import { ROLES } from '../lib/roles.ts';
import { Icon } from './ui.tsx';

/** Pick your job and see what TestPilot does for you. */
export function Roles({ onSample }: { onSample(id: string): void }) {
  const [at, setAt] = useState(ROLES[0].id), r = ROLES.find((x) => x.id === at)!;
  return <div className="roles"><div className="role-names" role="group" aria-label="Your job">{ROLES.map((x) => <button key={x.id} type="button" aria-pressed={x.id === at} onClick={() => setAt(x.id)}>{x.name}</button>)}</div>
    <div className="panel role" aria-live="polite" key={r.id}><p className="role-when">{r.when}</p><dl><div><dt>What you do</dt><dd>{r.does}</dd></div><div><dt>What you get</dt><dd>{r.gets}</dd></div></dl><button type="button" className="btn solid" onClick={() => onSample(r.sample)}>{r.go}<Icon name="next" /></button></div></div>;
}
