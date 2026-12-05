/**
 * The one number formatter (UX4, ADR 0105): every number the app shows goes through
 * `format(value, kind)`. Display only: stored, sent and computed values keep their full
 * precision. The digits of each kind live in `DIGITS`, the one table (DEF1 makes it a setting).
 *
 * - Rounding is `Intl`'s half away from zero (`halfExpand`), not `toFixed`'s binary one.
 * - Exactly the kind's digits (12.50, 1.90%); whole kinds have no point.
 * - The minus is the true minus "−" (U+2212); `signed` adds "+" to a positive value; a value that
 *   rounds to zero has no sign.
 * - `%` with no space; the currency sign before the number (−₪1,234.00); units go in headers.
 * - Exceptions (user's decision 2026-12-05): a price shows its symbol's tick (`decimals`), a
 *   crypto quantity up to 4 significant digits, statistics (`stat`) and the ₪/$ rate (`fx`) 3.
 * - A missing or non-finite value is "—".
 */
export type FormatKind =
  | 'price'
  | 'percent'
  | 'fraction'
  | 'money'
  | 'ratio'
  | 'number'
  | 'bps'
  | 'stat'
  | 'fx'
  | 'quantity'
  | 'count'
  | 'volume';

/** The digits after the point of each kind (null: by the call: a price's tick, a crypto's
 *  significant digits). `fraction` is a fraction shown as a percent (0.019 → 1.90%). */
export const DIGITS: Record<FormatKind, number | null> = {
  price: 2,
  percent: 2,
  fraction: 2,
  money: 2,
  ratio: 2,
  number: 2,
  bps: 2,
  stat: 3,
  fx: 3,
  quantity: 2,
  count: 0,
  volume: 2,
};

export interface FormatOptions {
  /** "+" on a positive value (a change, a return, a P&L). */
  signed?: boolean;
  /** A price's digits: its symbol's tick (`SymbolInfo.decimals`, 0–8). */
  decimals?: number;
  /** A money kind's sign before the number: '₪' or '$' (or a code); none by default. */
  currency?: string | undefined;
  /** A crypto quantity: up to 4 significant digits instead of 2 decimals. */
  crypto?: boolean;
}

const MINUS = '−';
const cache = new Map<string, Intl.NumberFormat>();

function formatter(key: string, options: Intl.NumberFormatOptions): Intl.NumberFormat {
  let f = cache.get(key);
  if (f === undefined) {
    f = new Intl.NumberFormat('en-US', { roundingMode: 'halfExpand', ...options });
    cache.set(key, f);
  }
  return f;
}

function options(kind: FormatKind, opts: FormatOptions): [string, Intl.NumberFormatOptions] {
  const sign = opts.signed === true ? 'exceptZero' : 'negative';
  if (kind === 'volume') {
    return [`v${sign}`, { notation: 'compact', maximumFractionDigits: 2, signDisplay: sign }];
  }
  if (kind === 'quantity' && opts.crypto === true) {
    return [`q${sign}`, { maximumSignificantDigits: 4, signDisplay: sign }];
  }
  const digits = kind === 'price' ? (opts.decimals ?? 2) : (DIGITS[kind] ?? 2);
  return [
    `${String(digits)}${sign}`,
    { minimumFractionDigits: digits, maximumFractionDigits: digits, signDisplay: sign },
  ];
}

/** A number as the app shows it; see the module's comment. */
export function format(
  value: number | null | undefined,
  kind: FormatKind,
  opts: FormatOptions = {},
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  const shown = kind === 'fraction' ? value * 100 : value;
  const text = formatter(...options(kind, opts)).format(shown);
  const negative = text.startsWith('-');
  const plus = text.startsWith('+');
  const body = negative || plus ? text.slice(1) : text;
  const sign = negative ? MINUS : plus ? '+' : '';
  const unit = kind === 'percent' || kind === 'fraction' ? '%' : kind === 'bps' ? ' bps' : '';
  const currency = kind === 'money' ? (opts.currency ?? '') : '';
  return `${sign}${currency}${body}${unit}`;
}

/** A price with its symbol's digits, e.g. (6910.39, 2) -> "6,910.39". */
export function formatPrice(value: number, decimals: number): string {
  return format(value, 'price', { decimals });
}

/** A fraction as a percent (0.0841 -> "8.41%"); none -> "—". */
export function formatFraction(value: number | null | undefined): string {
  return format(value, 'fraction');
}

/** Percent with two decimals and a % sign, e.g. -1.9 -> "−1.90%". */
export function formatPercent(value: number): string {
  return format(value, 'percent');
}

export type Direction = 'up' | 'down' | 'flat';

export function direction(change: number | null): Direction {
  if (change === null || change === 0) return 'flat';
  return change > 0 ? 'up' : 'down';
}

/** Volume in compact form, e.g. 45_230_000 -> "45.23M", 950 -> "950". */
export function formatVolume(value: number): string {
  return format(value, 'volume');
}

/** "1.2K BTC": a value and its unit, where it has one. */
export function withUnit(text: string, unit = ''): string {
  return unit === '' ? text : `${text} ${unit}`;
}

/** Value with an explicit sign, e.g. 0.38 -> "+0.38", -1.2 -> "−1.20", 0 -> "0.00". */
export function formatSigned(value: number, decimals: number): string {
  return format(value, 'price', { decimals, signed: true });
}

/** Change and change percent, as the legend and the symbol card show it: "+0.18 (+0.77%)". */
export function formatChange(change: number, changePct: number, decimals: number): string {
  return `${formatSigned(change, decimals)} (${format(changePct, 'percent', { signed: true })})`;
}

/** A count with its noun, e.g. (1, 'drawing') -> "1 drawing", (3, 'drawing') -> "3 drawings". */
export function plural(n: number, word: string): string {
  return `${String(n)} ${word}${n === 1 ? '' : 's'}`;
}

/** "1234567.5" -> "1,234,567.5": commas in the integer part only (G0). */
export function groupThousands(text: string): string {
  return text.replace(/^-?\d+/, (int) => int.replace(/\B(?=(\d{3})+(?!\d))/g, ','));
}

/** Bounds this far out are not worth saying ("from 0 to 1e15": "0 or more"), unless crossed. */
const UNSAID = 1e12;

/**
 * Whether `value` fits a field's bounds, and if not, why (UX2): null when it fits. `min` and `max`
 * are inclusive; `above` is an exclusive lower bound (a value must be greater: a capital, a risk).
 */
export function rangeProblem(
  value: number,
  {
    min,
    max,
    above,
  }: { min?: number | undefined; max?: number | undefined; above?: number | undefined },
): string | null {
  const low = min ?? -Infinity;
  const high = max ?? Infinity;
  if (
    Number.isFinite(value) &&
    value >= low &&
    value <= high &&
    (above === undefined || value > above)
  ) {
    return null;
  }
  const say = (n: number) => groupThousands(String(n));
  // A far bound is said only when it is the one crossed.
  const upper = high < UNSAID || value > high ? high : null;
  if (above !== undefined) {
    return upper === null
      ? `Enter a number above ${say(above)}.`
      : `Enter a number above ${say(above)}, up to ${say(upper)}.`;
  }
  const lower = low > -UNSAID || value < low ? low : null;
  if (lower !== null && upper !== null)
    return `Enter a number from ${say(lower)} to ${say(upper)}.`;
  if (lower !== null) return `Enter a number of ${say(lower)} or more.`;
  if (upper !== null) return `Enter a number of ${say(upper)} or less.`;
  return 'Enter a number.';
}

/** What a number field holds (UX1): it is at least wide enough for its kind's widest value. */
export type NumberKind = 'money' | 'price' | 'percent' | 'count';

/** The widest value each kind shows whole, grouped as the field shows it. */
export const KIND_WIDEST: Record<NumberKind, string> = {
  money: '1,000,000,000',
  price: '123,456.78',
  percent: '-100.25',
  count: '1,000,000',
};

/** The room a unit takes on a field's right (UX2): 22 px for one sign (₪, $, %), more for a word
 *  (bps): its letters in `ch` and 14 px of padding. */
export function unitRoom(unit: string): string {
  return unit.length <= 1 ? '22px' : `calc(${String(unit.length)}ch + 14px)`;
}

/** A field's least width: its kind's widest value in digit widths (`ch`: a comma or a point is
 *  narrower, so it is an upper bound), the left padding (8 px), the right one (the unit's room;
 *  22 px kept for money and percent, which carry one; else 8 px) and the border (2 px). */
export function kindWidth(kind: NumberKind, unit?: string): string {
  const digits = `${String(KIND_WIDEST[kind].length)}ch`;
  if (unit !== undefined && unit.length > 1) return `calc(${digits} + ${unitRoom(unit)} + 10px)`;
  const right = unit !== undefined || kind === 'money' || kind === 'percent' ? 22 : 8;
  return `calc(${digits} + ${String(8 + right + 2)}px)`;
}

/** A currency's sign inside a money field (UX2): ₪ for ILS, $ for USD; any other code as it is. */
export function currencySign(code: string): string {
  return code === 'ILS' ? '₪' : code === 'USD' ? '$' : code;
}
