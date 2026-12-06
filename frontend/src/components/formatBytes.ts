import { format } from './formatNumber.ts';

const UNITS = ['B', 'KB', 'MB', 'GB'] as const;

/** Bytes in the largest unit that keeps the number under 1,000 (1 KB = 1,000 B). */
export function bytesText(bytes: number): string {
  let value = bytes;
  let unit = 0;
  while (value >= 1000 && unit < UNITS.length - 1) {
    value /= 1000;
    unit += 1;
  }
  return `${format(value, unit === 0 ? 'count' : 'number')} ${UNITS[unit] ?? 'B'}`;
}
