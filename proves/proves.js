// Generat per scripts/web_proves.py: fitxers de dades que la branca proves canvia respecte de main.
const PROVES_LOCALS = new Set([]);
const _fetch = window.fetch.bind(window);
window.fetch = (u, o) => {
  if (typeof u === 'string' && u.startsWith('../')) {
    const p = u.slice(3).split(/[?#]/)[0];
    if (PROVES_LOCALS.has(p)) u = u.slice(3);
  }
  return _fetch(u, o);
};
