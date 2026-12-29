/** Read a public pull request or file from GitHub, straight from this browser. */
const API = 'https://api.github.com/repos/';
const RAW = 'https://raw.githubusercontent.com/';
const MOST = 20;

export type Pulled = { name: string; note?: string; files: Record<string, string>; before?: Record<string, string>; focus: string[]; link: string };

async function json(path: string): Promise<any> { // eslint-disable-line @typescript-eslint/no-explicit-any
  let r: Response;
  try { r = await fetch(API + path, { headers: { Accept: 'application/vnd.github+json' } }); } catch { throw new Error('GitHub could not be reached.'); }
  if (r.status === 404) throw new Error('GitHub does not show that. It may be private, or the address may be wrong.');
  if (r.status === 403 || r.status === 429) throw new Error('GitHub allows 60 requests an hour without signing in, and they are used up. Try again later, or paste the code.');
  if (!r.ok) throw new Error('GitHub did not answer as expected.');
  return r.json();
}
async function text(repo: string, ref: string, path: string): Promise<string | null> {
  try { const r = await fetch(`${RAW}${repo}/${ref}/${path.split('/').map(encodeURIComponent).join('/')}`); return r.ok ? await r.text() : null; } catch { return null; }
}

const isTest = (p: string) => /(^|\/)(tests?\/|test_[^/]*$|conftest\.py$)|_test\.py$/.test(p);

export async function fromGitHub(address: string): Promise<Pulled> {
  const link = address.trim().replace(/^(?!https?:)/, 'https://');
  const pull = /github\.com\/([\w.-]+)\/([\w.-]+)\/pull\/(\d+)/.exec(link);
  if (pull) return request(pull[1], pull[2], +pull[3]);
  const file = /github\.com\/([\w.-]+)\/([\w.-]+)\/blob\/([^/]+)\/(.+?\.py)(?:[?#].*)?$/.exec(link);
  if (file) {
    const [, owner, name, ref, path] = file, repo = `${owner}/${name}`, clean = decodeURIComponent(path), source = await text(repo, ref, clean);
    if (source === null) throw new Error('GitHub does not show that file. It may be private, or the address may be wrong.');
    const files = { [clean]: source, ...(await neighbours(repo, ref, { [clean]: source })) };
    return { name: clean.split('/').at(-1)!, files, focus: [clean], link };
  }
  throw new Error('Paste the address of a pull request, or of a Python file on GitHub.');
}

async function request(owner: string, name: string, number: number): Promise<Pulled> {
  const repo = `${owner}/${name}`, pull = await json(`${repo}/pulls/${number}`);
  const [list, compared] = await Promise.all([json(`${repo}/pulls/${number}/files?per_page=100`), json(`${repo}/compare/${pull.base.sha}...${pull.head.sha}?per_page=1`).catch(() => null)]);
  const start: string = compared?.merge_base_commit?.sha ?? pull.base.sha, head: string = pull.head.sha, from: string = pull.head.repo?.full_name ?? repo;
  const python = (list as { filename: string; previous_filename?: string; status: string }[]).filter((f) => f.filename.endsWith('.py') && !isTest(f.filename));
  if (!python.length) throw new Error('This pull request changes no Python code outside its tests.');
  if (python.length > MOST) throw new Error(`This pull request changes ${python.length} Python files. This page takes up to ${MOST}. Use the command line tool for larger ones.`);
  const files: Record<string, string> = {}, before: Record<string, string> = {};
  await Promise.all(python.map(async (f) => {
    const [a, b] = await Promise.all([f.status === 'added' ? null : text(repo, start, f.previous_filename ?? f.filename), f.status === 'removed' ? null : text(from, head, f.filename)]);
    if (a !== null) before[f.filename] = a;
    if (b !== null) files[f.filename] = b;
  }));
  if (!Object.keys(files).length) throw new Error('The changed files could not be downloaded.');
  const around = await neighbours(repo, start, { ...before, ...files });
  return { name: `${name} #${number}`, note: String(pull.title ?? ''), files: { ...around, ...files }, before: { ...around, ...before }, focus: Object.keys(files), link: `https://github.com/${repo}/pull/${number}` };
}

/** Files of the same repository that the code imports, so that it can load. */
async function neighbours(repo: string, ref: string, have: Record<string, string>): Promise<Record<string, string>> {
  const tree = await json(`${repo}/git/trees/${ref}?recursive=1`).catch(() => null);
  if (!tree?.tree) return {};
  const paths = (tree.tree as { path: string; type: string }[]).filter((t) => t.type === 'blob' && t.path.endsWith('.py')).map((t) => t.path), out: Record<string, string> = {};
  let look = Object.entries(have);
  for (let round = 0; round < 2 && Object.keys(out).length < 30; round++) {
    const wanted = new Set<string>();
    for (const [path, source] of look) for (const module of imports(path, source)) {
      const end = module.replaceAll('.', '/'), hit = paths.filter((p) => p === `${end}.py` || p === `${end}/__init__.py` || p.endsWith(`/${end}.py`) || p.endsWith(`/${end}/__init__.py`)).sort((a, b) => a.length - b.length)[0];
      if (hit && !have[hit] && !out[hit]) wanted.add(hit);
    }
    look = [];
    await Promise.all([...wanted].slice(0, 30 - Object.keys(out).length).map(async (p) => { const s = await text(repo, ref, p); if (s !== null) { out[p] = s; look.push([p, s]); } }));
  }
  return out;
}

export function imports(path: string, source: string): string[] {
  const out: string[] = [], folder = path.split('/').slice(0, -1);
  for (const line of source.split('\n')) {
    const from = /^\s*from\s+(\.*)([\w.]*)\s+import\s+(.+)/.exec(line), plain = /^\s*import\s+(.+)/.exec(line);
    if (from) {
      const base = from[1] ? [...folder.slice(0, folder.length - from[1].length + 1), ...(from[2] ? from[2].split('.') : [])].join('.') : from[2];
      if (base) out.push(base);
      for (const n of from[3].replace(/[()\\#].*/, '').split(',')) { const w = n.trim().split(/\s+/)[0]; if (/^\w+$/.test(w)) out.push(base ? `${base}.${w}` : w); }
    } else if (plain) for (const n of plain[1].split(',')) { const w = n.trim().split(/\s+/)[0]; if (/^[\w.]+$/.test(w)) out.push(w); }
  }
  return [...new Set(out)];
}
