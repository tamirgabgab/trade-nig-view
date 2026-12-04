/** Fixed-decimal price with thousands separators, e.g. 6910.39 -> "6,910.39". */
export function formatPrice(value: number, decimals: number): string {
  return value.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/** A price as a field shows it: rounded to the symbol's tick (its decimals), without grouping,
 *  e.g. (22.422522013, 2) -> "22.42". Only what is shown: the stored price keeps its value. */
export function priceField(value: number, decimals: number): string {
  return value.toFixed(decimals);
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

/** A label that ends in its unit ("Price ₪", "Risk %") -> its words and the unit. */
export function splitUnit(label: string): [text: string, unit: string | undefined] {
  const match = /^(.*\S)\s+(₪|%|\$)$/.exec(label);
  return match ? [match[1] ?? label, match[2]] : [label, undefined];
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

/** A field's least width: its kind's widest value in digit widths (`ch`: a comma or a point is
 *  narrower, so it is an upper bound), the left padding (8 px), the right one (22 px with a unit,
 *  kept for money and percent, which carry one; else 8 px) and the border (2 px). */
export function kindWidth(kind: NumberKind, unit: boolean): string {
  const right = unit || kind === 'money' || kind === 'percent' ? 22 : 8;
  return `calc(${String(KIND_WIDEST[kind].length)}ch + ${String(8 + right + 2)}px)`;
}
