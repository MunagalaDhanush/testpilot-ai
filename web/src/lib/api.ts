/** The optional AI features. The site works without them. */
export type Health = { ai: boolean; model: string | null; free: boolean };
export const OFF: Health = { ai: false, model: null, free: false };
export const FREE_PLAN = 'On this plan, Google may use what you send to improve its products, and people may read it. Do not use it for confidential code.';

export async function health(): Promise<Health> {
  try {
    const b = await (await fetch('/api/health')).json();
    return { ai: b.ai === true, model: b.model ?? null, free: b.free === true };
  } catch { return OFF; }
}

export async function post<T>(what: 'ideas' | 'fix' | 'ask', body: object): Promise<T> {
  let reply: Response;
  try { reply = await fetch(`/api/${what}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); }
  catch { throw new Error('The server could not be reached.'); }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || !data) throw new Error(data?.error ?? 'The AI did not answer.');
  return data as T;
}
export type Idea = { call: string; expected: string; quote: string; why: string };
export type Said = { parts: { text: string; from: 'work' | 'help' }[]; removed: number; next: string[] };
