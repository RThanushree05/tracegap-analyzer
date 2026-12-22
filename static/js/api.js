export class AnalysisError extends Error {
  constructor(message, kind = "server") {
    super(message);
    this.kind = kind;
  }
}

/**
 * POST the ZIP to /api/upload. XMLHttpRequest rather than fetch because it
 * reports upload progress, which matters for large projects.
 */
export function uploadProject(file, { onProgress, signal }) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload");

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(e.loaded / e.total);
    };
    xhr.upload.onload = () => onProgress?.(1);

    xhr.onload = () => {
      let body = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* not JSON: handled below */
      }

      if (xhr.status >= 200 && xhr.status < 300 && body) {
        resolve(body);
        return;
      }

      const detail = body && typeof body.detail === "string" ? body.detail : null;

      if (xhr.status >= 400 && xhr.status < 500) {
        reject(new AnalysisError(detail ?? `The analyzer rejected this upload (HTTP ${xhr.status}).`, "rejected"));
      } else {
        reject(
          new AnalysisError(
            detail ?? `The analyzer failed while processing this project (HTTP ${xhr.status}). No result was produced.`,
            "server",
          ),
        );
      }
    };

    xhr.onerror = () =>
      reject(new AnalysisError("Could not reach the analyzer. Check that FastAPI is running: uvicorn main:app --reload", "network"));

    signal?.addEventListener("abort", () => {
      xhr.abort();
      reject(new DOMException("Cancelled", "AbortError"));
    });

    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

/**
 * Is the analyzer reachable? Any HTTP answer counts, so this also works with
 * a backend that has no /api/health route. Returns { ready, version }.
 */
export async function checkAnalyzer() {
  try {
    const res = await fetch("/api/health", { cache: "no-store" });
    if (res.ok) {
      const body = await res.json().catch(() => null);
      return { ready: true, version: body?.version ?? null };
    }
    return { ready: true, version: null };
  } catch {
    return { ready: false, version: null };
  }
}

export async function scanAction(scan, action, body = {}) {
  if (!scan.raw.scanId) throw new Error("Upload the project again to enable scan actions.");
  const response = await fetch(`/api/scans/${encodeURIComponent(scan.raw.scanId)}/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "The request failed.");
  return result;
}
