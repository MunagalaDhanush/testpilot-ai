import { useEffect, useState } from 'react';
import type { Health } from '../lib/api.ts';
import { AtWork, HowTo } from './Guide.tsx';
import { ask } from '../lib/engine.ts';
import { OWNER } from '../lib/owner.ts';
import type { Help } from '../lib/types.ts';

const TOPICS = [['guide', 'How to use it'], ['work', 'At work'], ['faq', 'Questions and answers'], ['accuracy', 'Accuracy and limits'], ['privacy', 'Privacy'], ['terms', 'Terms'], ['notices', 'Open-source notices']] as const;
const GROUPS: Record<string, string> = { start: 'Getting started', work: 'At work', results: 'Reading the results', requests: 'Pull requests', privacy: 'Your code', ai: 'AI', limits: 'Limits' };

export function Info({ topic, onPage, onSample, health }: { topic: string; onPage(p: string): void; onSample(id: string): void; health: Health }) {
  const now = TOPICS.find(([id]) => id === topic) ?? TOPICS[2];
  return <div className="info"><nav aria-label="Help pages">{TOPICS.map(([id, name]) => <button key={id} type="button" aria-current={id === now[0] ? 'page' : undefined} onClick={() => onPage(id)}>{name}</button>)}</nav><article><h1>{now[1]}</h1>{now[0] === 'guide' ? <HowTo onSample={onSample} /> : now[0] === 'work' ? <AtWork onSample={onSample} onPage={onPage} /> : now[0] === 'faq' ? <Faq /> : now[0] === 'accuracy' ? <Accuracy /> : now[0] === 'privacy' ? <Privacy health={health} /> : now[0] === 'terms' ? <Terms /> : <Notices />}</article></div>;
}
function Faq() {
  const [rows, setRows] = useState<Help | null>(null), [problem, setProblem] = useState('');
  useEffect(() => { void ask<Help>('help').then(setRows, (e: Error) => setProblem(e.message)); }, []);
  if (problem) return <p>{problem}</p>;
  if (!rows) return <div className="loading" role="status"><i />Opening the answers</div>;
  return <>{Object.entries(GROUPS).map(([id, name]) => <section key={id} className="faq"><h2>{name}</h2>{rows.filter((r) => r.topic === id).map((r) => <details key={r.question}><summary>{r.question}</summary><p>{r.answer}</p></details>)}</section>)}</>;
}
const Accuracy = () => <>
  <p>TestPilot reports what code does. Whether that is right is your decision.</p>
  <h2>What we measured</h2>
  <p>We ran it on the public functions of 15 modules from Python’s standard library. Other people wrote that code, it has almost no type hints, and TestPilot got no help. Of 98 functions, 87 could run on their own.</p>
  <table><tbody><tr><th scope="row">Lines that ran, on average</th><td>85%</td></tr><tr><th scope="row">Planted bugs</th><td>1,083</td></tr><tr><th scope="row">Caught by the first examples</th><td>59%</td></tr><tr><th scope="row">Caught after adding the examples it suggests</th><td>64%</td></tr><tr><th scope="row">No input found that shows a difference</th><td>36%</td></tr></tbody></table>
  <p>The last group mixes two things: changes that truly make no difference, and code that TestPilot never reached. Functions that need text in a special format, such as encoded mail, went worst. You can repeat the test with bench/standard_library.py in the source.</p>
  <h2>What it cannot do</h2>
  <ul><li>It cannot know what you meant. A result that is wrong but looks ordinary only comes up if you look at it, or if the description says otherwise.</li><li>It skips code that needs the network, files, the clock or random numbers.</li><li>It tests one call at a time, not long series of calls on the same object.</li><li>“No difference found” means that no input it tried gave another answer. It is not a proof.</li><li>The strength number only covers the kinds of small mistakes it can plant.</li><li>On this website, packages outside the standard library are replaced by stand-ins.</li></ul>
  <h2>About the AI</h2>
  <p>The AI can suggest calls, suggest a fix, and answer questions. Everything it suggests is run. If it expects another result than the code gives, you get a question, never an automatic verdict.</p></>;
const Privacy = ({ health }: { health: Health }) => <>
  <p>Last changed on {OWNER.updated}.</p>
  <h2>Your code stays in your browser</h2><p>Python is downloaded to your browser and runs there. Code that you paste, open or load from GitHub is not sent to our server. Your work is saved in this browser’s own storage, and deleting it on the home page removes it.</p>
  <h2>When you share</h2><p>“Ask a colleague” and the report are made in your browser. They contain function names, values and results from your code, so check them before you send them to someone outside your company.</p>
  <h2>When you use GitHub</h2><p>Your browser asks GitHub for the files directly. GitHub sees that request like any other visit.</p>
  <h2>When you use AI</h2><p>{health.ai ? `The AI buttons, and open questions to the companion, send the function, code around it and its results to ${health.model}. ${health.free ? 'This site uses the free plan. Google may use what is sent to improve its products, and people may read it. Do not send confidential code.' : 'This site uses a paid plan, where Google does not use what is sent to improve its products.'}` : 'AI is switched off on this site, so nothing is sent.'} We do not store your questions or your code.</p>
  <h2>What our server notes</h2><p>To keep the AI available for everyone, the server counts requests per network address for ten minutes, in memory. Our host, Vercel, keeps its usual technical logs. There are no cookies, no ads and no tracking.</p>
  <h2>Contact</h2><p><a href={`mailto:${OWNER.email}?subject=TestPilot%20privacy`}>{OWNER.email}</a></p></>;
const Terms = () => <>
  <p>Last changed on {OWNER.updated}. This is a plain summary, not reviewed by a lawyer.</p>
  <h2>Using TestPilot</h2><p>You may use this website for free, for your own work and for your company’s. Only open code that you are allowed to use.</p>
  <h2>What you get out</h2><p>The tests, comments and fixes made from your code are yours. The generated files need nothing from TestPilot.</p>
  <h2>No promises</h2><p>TestPilot is provided as it is. It can miss bugs and it can ask about results that are fine. Review tests and fixes before you rely on them. You are responsible for the code you ship.</p>
  <h2>The project itself</h2><p>© {OWNER.since} {OWNER.name}. All rights reserved. You may read the source and run it to try it out. Ask before you copy it, change it or sell it.</p>
  <h2>Names</h2><p>Python and pytest are named to say what TestPilot works with. Their owners have no part in this project. TestPilot is not related to other tools with a similar name.</p></>;
function Notices() {
  const [text, setText] = useState('');
  useEffect(() => { void fetch('/THIRD_PARTY_NOTICES.txt').then((r) => (r.ok ? r.text() : 'The list could not be loaded.')).then(setText, () => setText('The list could not be loaded.')); }, []);
  return <><p>TestPilot is built with the open-source software below. Each part keeps its own license.</p><pre className="notices" tabIndex={0} aria-label="Licenses">{text || 'Opening the list'}</pre></>;
}
