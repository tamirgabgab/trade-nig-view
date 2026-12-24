import { format } from '../components/formatNumber.ts';
import { formatBarTime } from '../components/formatClock.ts';

/** A fraction as a signed percent (0.123 -> "+12.30%"); none -> "—". */
export function signedPercent(value: number | null | undefined): string {
  return format(value, 'fraction', { signed: true });
}

/** A difference of two returns in percentage points (0.021 -> "+2.10"). */
export function points(value: number | null | undefined): string {
  return format(value === null || value === undefined ? value : value * 100, 'number', {
    signed: true,
  });
}

const ARROW = { up: '↑', down: '↓', flat: '→' } as const;

/** A trend as an arrow and its size: "↑ +3.10%"; the arrow says the direction without colour. */
export function trendText(value: number | null, direction: keyof typeof ARROW | null): string {
  return direction === null ? '—' : `${ARROW[direction]} ${signedPercent(value)}`;
}

/** `years` before an ISO date (29 February becomes 1 March). */
export function yearsBack(iso: string, years: number): string {
  const [y = 1970, m = 1, d = 1] = iso.split('-').map(Number);
  return new Date(Date.UTC(y - years, m - 1, d)).toISOString().slice(0, 10);
}

/**
 * A diverging cell colour (G4): the up colour for a positive value, the down colour for a negative
 * one, mixed into the background from `floor`% to 45% as |value| goes to `full`; none at zero (or
 * none).
 * The cell's text keeps the text colour (styles/tokens.test.ts checks it on the strongest mix).
 */
export function diverging(
  value: number | null,
  full: number,
  floor = 8,
  [pos, neg] = ['var(--color-gain-fill)', 'var(--color-loss-fill)'],
): string | undefined {
  if (value === null || value === 0) return undefined;
  const share = Math.round(floor + (45 - floor) * Math.min(Math.abs(value) / full, 1));
  const hue = value > 0 ? pos : neg;
  return `color-mix(in srgb, ${hue} ${String(share)}%, var(--color-bg))`;
}

/** The return that takes a period's strongest colour: a week moves less than three years. */
export const HEAT_FULL: Record<string, number> = {
  '1D': 0.03,
  '1W': 0.05,
  '1M': 0.1,
  '3M': 0.15,
  YTD: 0.25,
  '1Y': 0.3,
  '3Y': 0.6,
};

/** A cell's colour: the up or down colour by the size of the return (a diverging scale around a
 *  neutral zero, `diverging`); the text keeps the text colour. Shared with the Map (G4). */
export const heat = (value: number | null, period: string) =>
  diverging(value, HEAT_FULL[period] ?? 0.3);

/** A UTC day's first second as the chart's date (the research agent's holdout, NT7). */
export const dayOf = (t: number, zone: string) =>
  formatBarTime(new Date(t * 1000).toISOString().slice(0, 10), zone);
