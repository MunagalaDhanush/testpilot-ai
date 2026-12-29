/** Python in a web worker. It loads once, then answers one call at a time. */
import { ENGINE } from './engine-version.ts';

type Python = {
  FS: { mkdirTree(p: string): void; writeFile(p: string, t: string): void };
  unpackArchive(b: ArrayBuffer, kind: string): void;
  runPython(code: string): unknown;
};
type Call = (method: string, payload: string) => string;

const base = new URL('/py/', self.location.origin).href;
const tell = (x: object) => self.postMessage(x);
let call: Call | null = null;

const ready = (async () => {
  tell({ stage: 'python' });
  const engine = fetch(`${base}engine.json?v=${ENGINE}`).then((r) => { if (!r.ok) throw new Error('The engine could not be downloaded.'); return r.json() as Promise<{ files: Record<string, string>; wheels: string[] }>; });
  const { loadPyodide } = (await import(/* @vite-ignore */ `${base}pyodide.mjs`)) as { loadPyodide(o: object): Promise<Python> };
  const [py, { files, wheels }] = await Promise.all([loadPyodide({ indexURL: base }), engine]);
  tell({ stage: 'engine' });
  for (const [path, text] of Object.entries(files)) {
    const full = `/engine/${path}`;
    py.FS.mkdirTree(full.slice(0, full.lastIndexOf('/')));
    py.FS.writeFile(full, text);
  }
  const packs = await Promise.all(wheels.map((w) => fetch(`${base}wheels/${w}`).then((r) => r.arrayBuffer())));
  for (const p of packs) py.unpackArchive(p, 'wheel');
  py.runPython("import sys; sys.path.insert(0, '/engine')");
  call = py.runPython('from testpilot.bridge import call; call') as Call;
  tell({ stage: 'ready' });
})();
ready.catch((e: unknown) => tell({ stage: 'failed', why: e instanceof Error ? e.message : String(e) }));

self.onmessage = async ({ data }: MessageEvent<{ id: number; method: string; payload: object }>) => {
  try {
    await ready;
    tell({ id: data.id, started: true });
    tell({ id: data.id, reply: call!(data.method, JSON.stringify(data.payload)) });
  } catch (e) {
    tell({ id: data.id, reply: JSON.stringify({ error: e instanceof Error ? e.message.split('\n').filter(Boolean).at(-1) : String(e) }) });
  }
};
