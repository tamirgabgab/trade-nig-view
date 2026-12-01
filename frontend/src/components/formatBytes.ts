/** A disk size for a note: "25 kB", "0.5 MB", "98 MB", "1.2 GB" (decimal units, as the file manager shows
 *  them). */
export function formatBytes(bytes: number): string {
  if (bytes >= 1e9) return `${(bytes / 1e9).toFixed(1)} GB`;
  if (bytes > 0 && bytes < 1e5) return `${String(Math.max(1, Math.round(bytes / 1e3)))} kB`;
  if (bytes > 0 && bytes < 1e7) return `${(bytes / 1e6).toFixed(1)} MB`; // not "0 MB"
  return `${String(Math.round(bytes / 1e6))} MB`;
}
