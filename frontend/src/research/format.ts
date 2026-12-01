/** A fraction as a signed percent with one decimal (0.123 -> "+12.3%"); none -> "—". */
export function signedPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return '—';
  const text = (value * 100).toFixed(digits);
  // "-0.0" is zero: no sign.
  return `${Number(text) > 0 ? '+' : ''}${Number(text) === 0 ? (0).toFixed(digits) : text}%`;
}

/** A difference of two returns in percentage points (0.021 -> "+2.1"). */
export function points(value: number | null | undefined): string {
  return signedPercent(value).replace('%', '');
}

const ARROW = { up: '↑', down: '↓', flat: '→' } as const;

/** A trend as an arrow and its size: "↑ +3.1%"; the arrow says the direction without colour. */
export function trendText(value: number | null, direction: keyof typeof ARROW | null): string {
  return direction === null ? '—' : `${ARROW[direction]} ${signedPercent(value)}`;
}

/** `years` before an ISO date (29 February becomes 1 March). */
export function yearsBack(iso: string, years: number): string {
  const [y = 1970, m = 1, d = 1] = iso.split('-').map(Number);
  return new Date(Date.UTC(y - years, m - 1, d)).toISOString().slice(0, 10);
}
