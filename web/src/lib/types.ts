/** The shapes that the Python engine sends. See testpilot/session.py. */
export type Outcome = { how: 'returned' | 'raised' | 'stopped'; text: string; type: string; message: string; on_purpose: boolean; exact: boolean; printed: string; changed: Record<string, string>; after: Record<string, string>; line: number };
export type Doubt = { rule: string; weight: number; why: string; quote: string; expected: string };
export type Finding = { id: string; function: string; label: string; call: string; outcome: Outcome; doubts: Doubt[]; asks: boolean; weight: number; answer: 'yes' | 'no' | 'skip' | null; expected: string; usable: boolean; line: number; lines: number[] };
export type Exploration = { id: string; problem: string | null; tip: string | null; tried: number; paths: number; coverage: number; lines: number[]; seen: number[]; findings: Finding[] };
export type Fn = { id: string; path: string; name: string; module: string; line: number; end: number; source: string; doc: string; params: string[]; private: boolean; decisions: number; risk: { score: number; level: 'high' | 'medium' | 'low'; reasons: string[] }; skip: string | null; tip: string | null; touched: boolean; through: string };
export type Outline = { functions: Fn[]; errors: { path: string; why: string }[]; request: boolean };
export type Plant = { id: string; line: number; before: string; after: string; what: string; state: 'caught' | 'missed' | 'harmless'; by: string; cure: Finding | null };
export type Strength = { function: string; caught: number; missed: number; harmless: number; plants: Plant[] };
export type Difference = { id: string; label: string; call: string; count: number; before: Outcome; after: Outcome };
export type Change = { function: string; name: string; state: 'added' | 'removed' | 'same' | 'different' | 'unknown'; tried: number; changed: number; reached_by: string; note: string; old: string; new: string; differences: Difference[] };
export type Summary = { tests: number; bugs: number; waiting: number };
export type Envelope = {
  x: { name: string; marks: string[]; numeric: boolean; length: boolean }; y: { name: string; marks: string[]; numeric: boolean } | null;
  height: (number | null)[][]; way: number[][]; text: string[][]; ways: { how: string; type: string; on_purpose: boolean; example: string }[]; answers: string[]; fixed: [string, string][];
};
export type Checked = { ran: boolean; why?: string; tests: { name: string; file: string; passed: boolean; why: string }[]; passed: number; failed: number; seconds: number; ok: boolean; output: string; version: string };
export type Saved = { answers: Record<string, { answer: string; expected: string }>; adopted: Record<string, unknown[]> };
export type Advice = { mood: string; say: string; tips: { text: string; why?: string; go?: string; do?: string; button?: string }[]; asks: string[] };
export type FixTry = { error?: string; ok?: boolean; file?: string; path?: string; rows?: { id: string; call: string; label: string; was_wrong: boolean; passes: boolean; now: Outcome; expected: string }[] };
export type Help = { topic: string; question: string; answer: string }[];
export type Sample = { title: string; about: string; files: Record<string, string>; before?: Record<string, string>; request?: string };
/** A piece of work, as it is kept in this browser. */
export type Work = { id: string; name: string; from: 'sample' | 'paste' | 'files' | 'request'; link?: string; note?: string; files: Record<string, string>; before?: Record<string, string>; focus?: string[]; saved: Saved; slow: string[]; changed: number; waiting?: number; /** The files as they were opened. */ first?: Record<string, string> };
export type View = 'map' | 'function' | 'changes' | 'questions' | 'strength' | 'ship';
