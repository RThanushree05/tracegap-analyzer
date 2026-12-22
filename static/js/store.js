import { normalizeScan } from "./model.js";

// The current scan lives in memory and is mirrored to sessionStorage so a page
// reload keeps the result. sessionStorage can be unavailable or full, so every
// access is guarded and the app works without it.

const KEY = "tracegap.m2.current-scan";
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

export function saveCurrentScan(scan) {
  if (current !== scan) return;
  try {
    window.sessionStorage.setItem(KEY, JSON.stringify({
      raw: scan.raw, meta: { scannedAt: scan.scannedAt, elapsedMs: scan.elapsedMs },
    }));
  } catch (error) {
    console.warn("Scan could not be saved to session storage", error);
  }
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function clearScan() {
  current=null;
  try { window.sessionStorage.removeItem(KEY); } catch {}
  listeners.forEach(fn=>fn());
}
