import { lazy, Suspense, useState } from 'react';
import { Logo, Theme } from '../components/Frame.tsx';
import { Limit } from '../components/Limit.tsx';
import { Open } from '../components/Open.tsx';
import { Roles } from '../components/Roles.tsx';
import { Icon, Mark, Sure } from '../components/ui.tsx';
import { many } from '../lib/bench.ts';
import { draws } from '../lib/draws.ts';
import type { Work } from '../lib/types.ts';

const Tunnel = lazy(() => import('../three/Tunnel.tsx').then((m) => ({ default: m.Tunnel })));
const SAMPLES = [
  { id: 'office', name: 'Pay and invoices', text: 'Overtime, late fees, approvals and commission. Five rules are not followed. A good first one if you do not code.', icon: 'check' },
  { id: 'shop', name: 'Online shop', text: 'Discounts, shipping, loyalty points and a cart. Nine mistakes are hidden in it.', icon: 'questions' },
  { id: 'booking', name: 'Hotel pull request', text: 'The title says “Tidy up the rate code”. Four functions quietly changed.', icon: 'changes' },
  { id: 'text', name: 'Text helpers', text: 'Slugs, durations and names, the helpers every project ends up with.', icon: 'file' },
] as const;

/** A question from the shop sample, answered right on the page. */
function Try({ onSample }: { onSample(): void }) {
  const [said, setSaid] = useState<'yes' | 'no' | null>(null);
  return <div className="panel demo"><p className="demo-ask">Is this right?</p><p className="result big"><code>discounted(100.0, 150.0)</code> <span>gives</span> <code className="out">-50.0</code></p><p className="soft">A result below zero is unusual, and every value going in was normal.</p>
    {!said ? <div className="row choices"><button type="button" className="btn solid yes" onClick={() => setSaid('yes')}><Icon name="check" />Yes, that is right</button><button type="button" className="btn no" onClick={() => setSaid('no')}><Icon name="close" />No, it is wrong</button></div>
      : <div className="demo-out" role="status"><p>{said === 'yes' ? 'Now it is a test. Nobody can change this by accident.' : 'You found a bug. This test fails until the code refuses such a discount.'}</p><pre>{said === 'yes' ? 'def test_discounted_percent_over_100():\n    # Confirmed: a result below zero is unusual.\n    assert discounted(100.0, 150.0) == pytest.approx(-50.0)' : 'def test_discounted_after_the_fix():\n    # Fails today: it gives -50.0\n    with pytest.raises(ValueError):\n        discounted(100.0, 150.0)'}</pre><div className="row"><button type="button" className="btn solid" onClick={onSample}>Answer the other eight</button><button type="button" className="btn quiet" onClick={() => setSaid(null)}>Change my answer</button></div></div>}</div>;
}

export function Home({ dark, flip, work, onSample, onOpen, onReopen, onDelete, onPage }: { dark: boolean; flip(): void; work: Work[]; onSample(id: string): void; onOpen(w: Work): void; onReopen(w: Work): void; onDelete(id: string): void; onPage(p: string): void }) {
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  return <><section className="hero"><header className="top on-orange"><Logo onClick={() => scrollTo({ top: 0 })} /><nav aria-label="Page"><button type="button" onClick={() => jump('open')}>Open code</button><button type="button" onClick={() => onPage('guide')}>How to use it</button><button type="button" onClick={() => onPage('work')}>At work</button><button type="button" onClick={() => onPage('accuracy')}>Accuracy</button><button type="button" onClick={() => onPage('faq')}>Questions</button></nav><div className="top-end"><Theme dark={dark} flip={flip} /></div></header>
    {draws ? <Suspense fallback={null}><Tunnel dark={dark} /></Suspense> : <span className="flat-plane" aria-hidden="true"><Mark size={420} /></span>}
    <div className="hero-words"><h1>Find out what your code really does</h1><p>TestPilot flies your Python through hundreds of inputs, asks you about the odd results, and turns your answers into tests.</p><div className="row"><button type="button" className="btn solid big" onClick={() => onSample('shop')}>Try it with a sample</button><button type="button" className="btn big" onClick={() => jump('open')}>Use my own code</button></div></div>
    {draws && <p className="hero-note">Tilt it too far and the air lets go. Every piece of code has a point like that.</p>}</section>
    <main id="main" tabIndex={-1} className="home">
      <section className="new-here"><div><h2>New to testing? Start with this one</h2><p>Companies keep their rules in code: prices, pay, fees, limits. A test checks that a rule still works. You do not need to read code to spot a broken one.</p><button type="button" className="link" onClick={() => onPage('guide')}>Learn how to use TestPilot, step by step</button></div><Limit /></section>
      <section><h2>What is your job?</h2><p className="under">Pick one to see how it helps, then try it with an example.</p><Roles onSample={onSample} /><button type="button" className="link more" onClick={() => onPage('work')}>More about using it at a company</button></section>
      <section className="ask-first"><div><h2>Code can show what it does. Only you know what you meant.</h2><p>Most tools guess what the tests should say. TestPilot runs the code, picks out the results that look odd, and asks. Try the first one.</p></div><Try onSample={() => onSample('shop')} /></section>
      <section id="open"><h2>Bring your own code</h2><p className="under">It runs in Python inside your browser, so it is not uploaded.</p><Open onOpen={onOpen} /></section>
      {work.length > 0 && <section><h2>Your work</h2><ul className="works">{work.map((w) => <li key={w.id} className="panel"><button type="button" className="open" onClick={() => onReopen(w)}><strong>{w.name}</strong><span>{w.waiting ? `${many(w.waiting, 'question')} open` : w.waiting === 0 ? 'All settled' : 'Not run yet'}</span></button><Sure className="round" label={`Delete ${w.name}`} onYes={() => onDelete(w.id)}><Icon name="trash" /></Sure></li>)}</ul></section>}
      <section><h2>Or start with one of these</h2><p className="under">Four small made-up projects with real mistakes in them.</p><ul className="samples">{SAMPLES.map((s) => <li key={s.id}><button type="button" className="panel" onClick={() => onSample(s.id)}><Icon name={s.icon} size={24} /><strong>{s.name}</strong><span>{s.text}</span><em>Open it<Icon name="next" size={17} /></em></button></li>)}</ul></section>
      <section id="how" className="how"><h2>From code to proof</h2><ol>
        <li><Icon name="map" size={24} /><h3>It explores</h3><p>Hundreds of calls per function, aimed at every limit it finds. If a rule changes at 50, it tries 49.99, 50 and 50.01.</p></li>
        <li><Icon name="questions" size={24} /><h3>You decide</h3><p>A crash, a price below zero, a limit that the description and the code treat differently. You say yes or no.</p></li>
        <li><Icon name="strength" size={24} /><h3>It proves the tests</h3><p>It plants small bugs in your code, one at a time, and shows which ones your tests would miss.</p></li>
        <li><Icon name="ship" size={24} /><h3>You take them with you</h3><p>A plain pytest file, a comment for the pull request, and a check for every one after it.</p></li></ol></section>
      <section className="numbers"><h2>Measured on code it had never seen</h2><p className="under">We pointed it at 87 functions from Python’s own standard library, with no type hints and no help.</p><dl><div><dt>of their lines ran</dt><dd>85%</dd></div><div><dt>of 1,083 planted bugs caught</dt><dd>64%</dd></div><div><dt>AI used</dt><dd>None</dd></div></dl><button type="button" className="link" onClick={() => onPage('accuracy')}>How we measured, and where it falls short</button></section>
    </main></>;
}
