import type { Finding, Outcome } from '../lib/types.ts';
import { says } from '../lib/bench.ts';

/** A call and what came out of it. */
export function Result({ call, outcome, big }: { call: string; outcome: Outcome; big?: boolean }) {
  return <p className={`result${big ? ' big' : ''}`}><code>{call}</code> <span>{outcome.how === 'stopped' ? 'never finishes' : says(outcome)}</span>{outcome.how !== 'stopped' && <> <code className="out" data-how={outcome.how}>{outcome.text}</code></>}</p>;
}
export function State({ f }: { f: Finding }) {
  if (f.answer === 'yes') return <span className="state good">Confirmed</span>;
  if (f.answer === 'no') return <span className="state bad">Marked wrong</span>;
  if (f.answer === 'skip') return <span className="state">Skipped</span>;
  return f.asks ? <span className="state ask">Needs you</span> : <span className="state">Looks ordinary</span>;
}
