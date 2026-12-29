import { FIELDS, ROLES } from '../lib/roles.ts';
import { Icon } from '../components/ui.tsx';

const Shot = ({ name, alt }: { name: string; alt: string }) => <img className="shot" src={`/guide/${name}.webp`} alt={alt} width={1040} height={640} loading="lazy" />;
const WORDS: [string, string][] = [
  ['Function', 'A small machine inside a program. Values go in and a result comes out, such as an order total in and a shipping cost out.'],
  ['Input', 'A value that goes in. TestPilot tries hundreds of them.'],
  ['Test', 'An automatic check that a result is still right. It runs in a moment, as often as you like.'],
  ['Limit', 'The point where a rule changes, such as $50 for free shipping. Most mistakes live there.'],
  ['Pull request', 'A proposed change to shared code, waiting for someone to approve it.'],
  ['pytest', 'The most widely used tool for running Python tests. TestPilot writes files that it understands.'],
];

export const HowTo = ({ onSample }: { onSample(id: string): void }) => <>
  <p>You do not need any code to follow along. Read it once, then try the same steps in the pay and invoices sample. You can come back to this page from the bottom of every screen.</p>
  <button type="button" className="btn solid" onClick={() => onSample('office')}>Open the pay and invoices sample</button>
  <ol className="lesson">
    <li><h2>Bring some code</h2><p>Pick a sample, paste Python code, drop files, or give the address of a public pull request on GitHub. There is nothing to install and no account to make.</p></li>
    <li><h2>Read the overview</h2><p>Each row is one function. The bar on the left shows where a mistake would hurt most. An orange label means that TestPilot has a question about it.</p><Shot name="overview" alt="The overview, with one row for each function and orange labels for open questions" /></li>
    <li><h2>Answer the questions</h2><p>You see one result at a time, with the reason it stands out. Choose yes if it is right. Choose no if it is wrong, and write what it should be. If you do not know, press “Ask a colleague” and paste the question into an email or a chat.</p><Shot name="question" alt="One question about a late fee, with the answers yes, no and not sure" /></li>
    <li><h2>Check the strength</h2><p>TestPilot damages your code on purpose, one small change at a time. A green square means that your tests noticed. An orange one means that a mistake like this could slip through, and there is a button to add the missing example.</p><Shot name="strength" alt="Green and orange squares, one for each planted bug" /></li>
    <li><h2>Take the result with you</h2><p>Developers download the test file. Everyone else downloads the report in plain words, to print, send or keep.</p><Shot name="report" alt="The plain-language report, with a decision to tick and a line to write on" /></li>
  </ol>
  <h2>Words you will meet</h2><dl className="words">{WORDS.map(([w, t]) => <div key={w}><dt>{w}</dt><dd>{t}</dd></div>)}</dl></>;

export const AtWork = ({ onSample, onPage }: { onSample(id: string): void; onPage(p: string): void }) => <>
  <p>Companies put their rules into code: prices, pay, fees, limits, approvals. The people who know the rules often cannot read the code, and the people who write the code may not know every rule. TestPilot sits between them and turns each doubtful result into one clear question.</p>
  <h2>Who uses it, and for what</h2>
  <ul className="who">{ROLES.map((r) => <li key={r.id}><h3>{r.name}</h3><p>{r.when}</p><p><strong>You get:</strong> {r.gets.charAt(0).toLowerCase() + r.gets.slice(1)}</p><button type="button" className="link" onClick={() => onSample(r.sample)}>{r.go}<Icon name="next" size={16} /></button></li>)}</ul>
  <h2>The kind of mistake it finds</h2><p className="fine">These are made-up examples of typical rules, not stories from customers.</p>
  <div className="table-wrap" tabIndex={0} role="region" aria-label="Typical rules and mistakes in each field"><table className="fields"><thead><tr><th scope="col">Field</th><th scope="col">Rules in code</th><th scope="col">A mistake that hides easily</th></tr></thead><tbody>{FIELDS.map(([a, b, c]) => <tr key={a}><th scope="row">{a}</th><td>{b}</td><td>{c}</td></tr>)}</tbody></table></div>
  <h2>How a team uses it in a week</h2>
  <ol className="week"><li>A developer changes the late fee rule and runs TestPilot.</li><li>It asks about day 30. The developer is not sure, so the question goes to accounting in plain words.</li><li>Accounting says that the fee starts on day 30. The developer marks the result as wrong and fixes the code.</li><li>That answer is now a test. It runs on every later change, so nobody has to ask it twice.</li></ol>
  <h2>Where it is not the right tool</h2>
  <ul><li>Checking screens, buttons and layouts in a browser</li><li>Code in other languages than Python</li><li>Systems that mostly talk to databases and other services</li><li>Security tests, load tests, or proof for a certification</li></ul>
  <h2>Before you use it at your company</h2>
  <ul><li>Ask whether you may open company code in a web tool. The code stays in your browser, but your company may still have a rule about it.</li><li>For private repositories, use the command line tool or the GitHub Action. They run where your code already is.</li><li>Do not use AI buttons with confidential code.</li></ul>
  <button type="button" className="btn" onClick={() => onPage('guide')}>Learn how to use it, step by step</button></>;
