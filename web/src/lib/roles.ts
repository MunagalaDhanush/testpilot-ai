/** Who uses TestPilot at work. The home page and the "At work" page both read this. */
export type Role = { id: string; name: string; when: string; does: string; gets: string; sample: 'shop' | 'booking' | 'text' | 'office'; go: string };
export const ROLES: Role[] = [
  { id: 'business', name: 'Business experts', when: 'You own a rule, such as who approves a purchase or when a late fee starts. You do not read code.', does: 'Read each question as a sentence and say whether the result is right.', gets: 'A record of the results you confirmed, and a list of the places where the software breaks your rule.', sample: 'office', go: 'Judge some pay and invoice rules' },
  { id: 'developer', name: 'Developers', when: 'You wrote or changed a function, and writing its tests is still to do.', does: 'Paste the code and answer the odd results. Skip the ordinary ones.', gets: 'A pytest file with the limits, the crashes and the empty cases already in it.', sample: 'shop', go: 'Test a small shop' },
  { id: 'tester', name: 'Testers and QA', when: 'You need the cases that nobody thought of, and you need to know when you have enough.', does: 'Look at what was tried, add your own calls, then plant bugs to see what slips through.', gets: 'A clear number for how many mistakes the tests would notice, and an example for the ones they miss.', sample: 'text', go: 'Check some text helpers' },
  { id: 'lead', name: 'Team leads and reviewers', when: 'A pull request says “small cleanup” and you have ten minutes.', does: 'Open its address. The old and the new code run on the same inputs.', gets: 'A list of every result that changed, before you approve it.', sample: 'booking', go: 'Review a pull request' },
  { id: 'data', name: 'Data analysts and engineers', when: 'Your report depends on small Python functions that clean text, convert units or work out rates.', does: 'Run them on empty lists, missing values, zeros and strange text.', gets: 'Fewer wrong numbers on a dashboard, because the odd inputs were tried first.', sample: 'text', go: 'Try some data helpers' },
  { id: 'learner', name: 'Students and new hires', when: 'You are learning Python, or you inherited code that nobody can explain.', does: 'Open a function and look at its picture, its examples and its different ways through.', gets: 'A feeling for what the code does, without changing anything.', sample: 'shop', go: 'Look around in a shop' },
];
export const FIELDS: [string, string, string][] = [
  ['Finance and accounting', 'Fees, interest, rounding, approval limits', 'A fee that should start on day 30 starts on day 31'],
  ['Retail and online shops', 'Discounts, shipping, loyalty points', 'Two discounts together make a price negative'],
  ['Human resources', 'Overtime, leave, bonuses', 'Someone with exactly five years of service gets the lower bonus'],
  ['Insurance', 'Claim limits, waiting periods, age groups', 'A claim at exactly the limit is refused'],
  ['Logistics and travel', 'Weights, zones, dates, booking rules', 'A stay of seven nights loses its weekly price'],
  ['Data and reporting', 'Averages, cleaning, unit conversion', 'A month without orders stops the whole report'],
];
