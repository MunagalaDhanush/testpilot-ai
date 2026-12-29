/** Collect the licenses of every package that ships with the app. Run `npm run notices` after changing dependencies. */
import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';

const lock = JSON.parse(readFileSync('package-lock.json', 'utf8')).packages;
const rows = [];
for (const [path, info] of Object.entries(lock)) {
  if (!path.includes('node_modules/') || info.dev || info.link || info.optional || !existsSync(path)) continue;
  const pkg = JSON.parse(readFileSync(`${path}/package.json`, 'utf8'));
  const file = readdirSync(path).find((f) => /^licen[sc]e/i.test(f));
  rows.push({ name: pkg.name, version: pkg.version, license: typeof pkg.license === 'string' ? pkg.license : 'See text', text: file ? readFileSync(`${path}/${file}`, 'utf8').trim() : '' });
}
// Python itself, its standard library and pytest travel with the site too.
rows.push({ name: 'CPython, inside Pyodide', version: '3.14.2', license: 'PSF-2.0', text: 'Copyright (c) 2001 Python Software Foundation. All rights reserved. The full license is at https://docs.python.org/3/license.html' });
for (const wheel of readdirSync('vendor/wheels').filter((x) => x.endsWith('.whl'))) {
  const [name, version] = wheel.split('-');
  const list = execFileSync('unzip', ['-Z1', `vendor/wheels/${wheel}`], { encoding: 'utf8' }).split('\n').filter((f) => /dist-info\/.*licen[sc]e/i.test(f) && !f.endsWith('/'));
  rows.push({ name, version, license: name === 'packaging' ? 'Apache-2.0 OR BSD-2-Clause' : name === 'pygments' ? 'BSD-2-Clause' : 'MIT', text: list.map((f) => execFileSync('unzip', ['-p', `vendor/wheels/${wheel}`, f], { encoding: 'utf8' }).trim()).join('\n\n') });
}
rows.push({ name: 'Particle Agent', version: 'copy in web/src/vendor/particle-agent', license: 'MIT', text: readFileSync('src/vendor/particle-agent/LICENSE', 'utf8').trim() });
rows.sort((a, b) => a.name.localeCompare(b.name));
// Packages often share one license text, so each text appears once.
const groups = new Map();
for (const r of rows) { const key = r.text || `${r.license}. The package has no license file.`; groups.set(key, [...(groups.get(key) ?? []), r]); }
const body = [...groups].map(([text, list]) => `${list.map((r) => `${r.name} ${r.version} (${r.license})`).join('\n')}\n\n${text}`).join(`\n\n${'-'.repeat(72)}\n\n`);
writeFileSync('public/THIRD_PARTY_NOTICES.txt', `TestPilot includes the open-source software below. Each part keeps its own license.\n\n${'-'.repeat(72)}\n\n${body}\n`);
console.log(`${rows.length} packages. Licenses: ${[...new Set(rows.map((r) => r.license))].join(', ')}`);
