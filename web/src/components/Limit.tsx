import { useState } from 'react';
import { Icon } from './ui.tsx';

const COSTS = [[48, 3.99], [49, 3.99], [50, 3.99], [51, 0], [52, 0]] as const;
/** The first lesson: a rule, five orders, and one of them is wrong. */
export function Limit() {
  const [at, setAt] = useState<number | null>(null), right = at === 50;
  return <div className="panel limit"><p className="limit-rule">The rule: <strong>shipping is free for orders of $50 or more.</strong></p><p className="soft">Here is what the software charges. Which order is wrong?</p>
    <div className="orders" role="group" aria-label="Orders and their shipping cost">{COSTS.map(([order, cost]) => <button key={order} type="button" aria-pressed={at === order} data-wrong={at !== null && order === 50} onClick={() => setAt(order)}><span className="bar" aria-hidden="true"><i style={{ height: cost ? '100%' : '5px' }} /></span><strong>{cost ? `$${cost}` : 'Free'}</strong><span>${order} order</span></button>)}</div>
    <p className="limit-say" role="status">{at === null ? 'Pick one.' : right ? <><Icon name="check" size={18} />Yes. $50 is “50 or more”, so it should be free. The code says “more than 50”.</> : at < 50 ? 'That one is fine. It is below $50, so the customer pays.' : 'That one is fine. It is above $50, so it is free.'}</p>
    {at !== null && <p className="soft">People test $20 and $100, and both look right. Mistakes hide at the edge. TestPilot always tries the edge.</p>}</div>;
}
