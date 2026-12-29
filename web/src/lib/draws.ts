/** Can this browser draw in 3D? Without it, the page works the same and shows no scenes. */
export const draws = (() => { try { const c = document.createElement('canvas').getContext('webgl2'); c?.getExtension('WEBGL_lose_context')?.loseContext(); return !!c; } catch { return false; } })();
