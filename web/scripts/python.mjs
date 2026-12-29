/** Put Python, the engine and pytest where the browser can load them. Runs before every build. */
import { cpSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const web = fileURLToPath(new URL('..', import.meta.url));
const engine = join(web, '..', 'testpilot');
const out = join(web, 'public', 'py');
rmSync(out, { recursive: true, force: true });
mkdirSync(join(out, 'wheels'), { recursive: true });

for (const file of ['pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide-lock.json']) cpSync(join(web, 'node_modules', 'pyodide', file), join(out, file));
const wheels = readdirSync(join(web, 'vendor', 'wheels')).filter((f) => f.endsWith('.whl'));
for (const file of wheels) cpSync(join(web, 'vendor', 'wheels', file), join(out, 'wheels', file));

const files = {};
const walk = (folder) => {
  for (const name of readdirSync(folder)) {
    const path = join(folder, name);
    if (statSync(path).isDirectory()) { if (name !== '__pycache__') walk(path); }
    else if (/\.(py|txt)$/.test(name) && !['cli.py', '__main__.py'].includes(name)) files[`testpilot/${relative(engine, path).replaceAll('\\', '/')}`] = readFileSync(path, 'utf8');
  }
};
walk(engine);
const text = JSON.stringify({ files, wheels });
writeFileSync(join(out, 'engine.json'), text);
writeFileSync(join(web, 'src', 'lib', 'engine-version.ts'), `// Written by scripts/python.mjs, so that a new engine is never hidden by an old cached one.\nexport const ENGINE = '${createHash('sha256').update(text).digest('hex').slice(0, 12)}';\n`);
console.log(`Engine ready: ${Object.keys(files).length} files, ${wheels.length} packages`);
