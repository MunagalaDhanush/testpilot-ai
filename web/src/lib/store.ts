/** Work is kept in this browser only. */
import type { Work } from './types.ts';

const KEY = 'testpilot-work';
const MOST = 12;

export function load(): Work[] {
  try { const x = JSON.parse(localStorage.getItem(KEY) ?? '[]'); return Array.isArray(x) ? x : []; } catch { return []; }
}
/** False when the browser has no room or does not allow it. */
export function keep(list: Work[]): boolean {
  const rows = [...list].sort((a, b) => b.changed - a.changed).slice(0, MOST);
  while (rows.length) {
    try { localStorage.setItem(KEY, JSON.stringify(rows)); return rows.length === Math.min(list.length, MOST); } catch { rows.pop(); }
  }
  try { localStorage.removeItem(KEY); } catch { /* not allowed here */ }
  return list.length === 0;
}
export const newId = () => crypto.randomUUID().slice(0, 8);
