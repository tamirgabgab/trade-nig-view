import { format } from './formatNumber.ts';

/** A disk size for a note: "25 kB", "0.50 MB", "98 MB", "1.20 GB" (decimal units, as the file manager
 *  shows them). */
export function formatBytes(bytes: number): string {
  if (bytes >= 1e9) return `${format(bytes / 1e9, 'number')} GB`;
  if (bytes > 0 && bytes < 1e5)
    return `${format(Math.max(1, Math.round(bytes / 1e3)), 'count')} kB`;
  if (bytes > 0 && bytes < 1e7) return `${format(bytes / 1e6, 'number')} MB`; // not "0 MB"
  return `${format(Math.round(bytes / 1e6), 'count')} MB`;
}
