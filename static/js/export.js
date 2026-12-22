function fileName(scan, extension) {
  const safe = scan.projectName.replace(/[^a-zA-Z0-9._-]+/g, "-");
  return `tracegap-${safe}-${scan.scannedAt.slice(0, 10)}.${extension}`;
}

/** Downloads the analyzer's response exactly as it was returned. */
export function downloadJson(scan) {
  const blob = new Blob([JSON.stringify(scan.raw, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName(scan, "json");
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
