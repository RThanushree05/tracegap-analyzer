import { normalizeScan } from "./model.js";

// The current scan lives in memory and is mirrored to sessionStorage so a page
// reload keeps the result. sessionStorage can be unavailable or full, so every
// access is guarded and the app works without it.

const KEY = "tracegap.current-scan";
const listeners = new Set();
let current = restore();

function restore() {
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(KEY) ?? "null");
    if (saved?.raw) return normalizeScan(saved.raw, saved.meta);
  } catch {
    /* ignore: start with no scan */
  }
  return null;
}

export const getScan = () => current;

export function setScan(raw, meta) {
  current = normalizeScan(raw, meta);
  try {
    window.sessionStorage.setItem(KEY, JSON.stringify({ raw, meta }));
  } catch {
    /* result stays in memory only */
  }
  listeners.forEach((fn) => fn());
  return current;
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
