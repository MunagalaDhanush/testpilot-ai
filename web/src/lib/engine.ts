/** Calls the Python engine. If a call hangs, the worker is thrown away and a new one takes over. */
export type Stage = 'off' | 'python' | 'engine' | 'ready' | 'failed';
type Waiting = { resolve(v: unknown): void; reject(e: Error): void; timer?: number; limit: number };

export class Hung extends Error {}

let worker: Worker | null = null;
let next = 1;
let stage: Stage = 'off';
let reason = '';
const waiting = new Map<number, Waiting>();
const listeners = new Set<() => void>();

const set = (s: Stage, why = '') => { stage = s; reason = why; listeners.forEach((f) => f()); };
export const engineStage = () => stage;
export const engineReason = () => reason;
export const onStage = (f: () => void) => { listeners.add(f); return () => void listeners.delete(f); };

export function startEngine() {
  if (worker) return;
  const w = new Worker(new URL('./engine.worker.ts', import.meta.url), { type: 'module' });
  worker = w;
  set('python');
  w.onmessage = ({ data }: MessageEvent<{ stage?: Stage; why?: string; id?: number; started?: boolean; reply?: string }>) => {
    if (w !== worker) return;
    if (data.stage) { set(data.stage, data.why); if (data.stage === 'failed') fail(new Error(data.why || 'Python could not start in this browser.')); return; }
    const job = waiting.get(data.id!);
    if (!job) return;
    // The clock starts when Python starts on the call, so a slow download is not mistaken for a hang.
    if (data.started) { job.timer = window.setTimeout(() => { restart(new Hung('That took too long, so it was stopped.')); }, job.limit); return; }
    clearTimeout(job.timer);
    waiting.delete(data.id!);
    const { ok, error } = JSON.parse(data.reply!) as { ok?: unknown; error?: string };
    if (error) job.reject(new Error(error)); else job.resolve(ok);
  };
  w.onerror = () => { set('failed', 'Python could not start in this browser.'); fail(new Error('Python could not start in this browser.')); };
}

function fail(e: Error) {
  const all = [...waiting.values()];
  waiting.clear();
  for (const j of all) { clearTimeout(j.timer); j.reject(e); }
}

export function restart(e = new Error('Python was started again.')) {
  worker?.terminate();
  worker = null;
  fail(e);
  startEngine();
}

export function ask<T>(method: string, payload: object = {}, limit = 25_000): Promise<T> {
  startEngine();
  if (stage === 'failed') return Promise.reject(new Error(reason));
  return new Promise<T>((resolve, reject) => {
    const id = next++;
    waiting.set(id, { resolve: resolve as (v: unknown) => void, reject, limit });
    worker!.postMessage({ id, method, payload });
  });
}
