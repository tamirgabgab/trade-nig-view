/** Fixed-decimal price with thousands separators, e.g. 6910.39 -> "6,910.39". */
export function formatPrice(value: number, decimals: number): string {
  return value.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/** Percent with two decimals and a % sign, e.g. -1.9 -> "-1.90%". */
/** A fraction as a percent with two decimals (0.0841 -> "8.41%"); none -> "—". */
export function formatFraction(value: number | null | undefined): string {
  return value === null || value === undefined ? '—' : formatPercent(value * 100);
}

export function formatPercent(value: number): string {
  return `${value.toFixed(2)}%`;
}

export type Direction = 'up' | 'down' | 'flat';

export function direction(change: number | null): Direction {
  if (change === null || change === 0) return 'flat';
  return change > 0 ? 'up' : 'down';
}

const COMPACT = new Intl.NumberFormat('en-US', {
  notation: 'compact',
  maximumFractionDigits: 2,
});

/** Volume in compact form, e.g. 45_230_000 -> "45.23M", 950 -> "950". */
export function formatVolume(value: number): string {
  return COMPACT.format(value);
}

/** "1.2K BTC": a value and its unit, where it has one. */
export function withUnit(text: string, unit = ''): string {
  return unit === '' ? text : `${text} ${unit}`;
}

/** Value with an explicit sign, e.g. 0.38 -> "+0.38", -1.2 -> "-1.20", 0 -> "0.00". */
export function formatSigned(value: number, decimals: number): string {
  const text = formatPrice(value, decimals);
  return value > 0 ? `+${text}` : text;
}

/** Change and change percent, as the legend and the symbol card show it: "+0.18 (+0.77%)". */
export function formatChange(change: number, changePct: number, decimals: number): string {
  return `${formatSigned(change, decimals)} (${changePct > 0 ? '+' : ''}${formatPercent(changePct)})`;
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
