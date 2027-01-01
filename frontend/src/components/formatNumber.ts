/**
 * The one number formatter (UX4, ADR 0105): every number the app shows goes through
 * `format(value, kind)`. Display only: stored, sent and computed values keep their full
 * precision. How it writes them is Settings › Numbers (DEF1, ADR 0120), `NumberSettings`; the
 * defaults are the look the user decided on 2026-12-05:
 *
 * - The kind's digits (12.50, 1.90%), at most 2 but for the exceptions; whole kinds have no point.
 * - Rounding by `Intl`'s `roundingMode` (half away from zero by default), not `toFixed`'s binary one.
 * - The minus is the true minus "−" (U+2212), or brackets; `signed` adds "+" to a positive value
 *   (unless "+" is off); a value that rounds to zero has no sign. "Red only" writes the minus
 *   too: `inColor` drops it where the value is coloured.
 * - `%` with no space; the currency sign before the number (−₪1,234.00); units go in headers.
 * - Exceptions (user's decision 2026-12-05): a price shows its symbol's tick (`decimals`) or the
 *   fixed price digits, a crypto quantity up to 4 significant digits, statistics (`stat`) and the
 *   ₪/$ rate (`fx`) 3 by default. Volume is compact (45.23M); money, numbers, quantities and
 *   counts too from the set size.
 * - A missing or non-finite value is "—". The backend's `app/display.py` is the twin; both pass
 *   `formatVectors.json`.
 * - Hide amounts (QW5, ADR 0254): while it is on, money and quantities are written ••••, here, so
 *   a place that shows one cannot forget; `yours` says otherwise for one value.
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

/** The kinds whose digits are a setting (`fraction` follows `percent`). */
export const DIGIT_KINDS = [
  'percent',
  'money',
  'ratio',
  'number',
  'bps',
  'quantity',
  'stat',
  'fx',
] as const;
export type DigitKind = (typeof DIGIT_KINDS)[number];
/** The exceptions that may take up to 4 digits; the rest at most 2 (the user's rule). */
export const WIDE_KINDS: readonly DigitKind[] = ['stat', 'fx'];

export const ROUNDINGS = ['halfExpand', 'halfEven', 'ceil', 'floor', 'trunc'] as const;
export type Rounding = (typeof ROUNDINGS)[number];
export const GROUPINGS = ['comma', 'space', 'none'] as const;
export const NEGATIVES = ['minus', 'parens', 'red'] as const;
export const COMPACTS = ['off', '10K', '100K', '1M', '1B'] as const;
export const ZEROS = ['digits', 'bare'] as const;
export const PRICE_MODES = ['tick', 'fixed'] as const;

/** Settings › Numbers (the settings document's `numbers`, in the stores' names). */
export interface NumberSettings {
  digits: Record<DigitKind, number>;
  price: (typeof PRICE_MODES)[number];
  priceDigits: number;
  rounding: Rounding;
  grouping: (typeof GROUPINGS)[number];
  negative: (typeof NEGATIVES)[number];
  plus: boolean;
  compact: (typeof COMPACTS)[number];
  zero: (typeof ZEROS)[number];
  colorGains: boolean;
}

/** The app's defaults: today's look, so nothing moves until the user changes it. */
export const NUMBER_DEFAULTS: NumberSettings = {
  digits: { percent: 2, money: 2, ratio: 2, number: 2, bps: 2, quantity: 2, stat: 3, fx: 3 },
  price: 'tick',
  priceDigits: 2,
  rounding: 'halfExpand',
  grouping: 'comma',
  negative: 'minus',
  plus: true,
  compact: 'off',
  zero: 'digits',
  colorGains: true,
};

const COMPACT_FROM: Record<NumberSettings['compact'], number> = {
  off: Infinity,
  '10K': 1e4,
  '100K': 1e5,
  '1M': 1e6,
  '1B': 1e9,
};

function whole(v: unknown, high: number, fallback: number): number {
  return typeof v === 'number' && Number.isInteger(v) && v >= 0 && v <= high ? v : fallback;
}

/** `v` if it is one of `all`, else `fallback` (a sanitizer's check). */
export function oneOf<T extends string>(all: readonly T[], v: unknown, fallback: T): T {
  return all.find((a) => a === v) ?? fallback;
}

/** Only well-formed number settings survive (from storage or the server); else the default. */
export function sanitizeNumbers(raw: unknown): NumberSettings {
  const r = (typeof raw === 'object' && raw !== null ? raw : {}) as Record<string, unknown>;
  const d = (typeof r['digits'] === 'object' && r['digits'] !== null ? r['digits'] : {}) as Record<
    string,
    unknown
  >;
  const D = NUMBER_DEFAULTS;
  const digits = Object.fromEntries(
    DIGIT_KINDS.map((k) => [k, whole(d[k], WIDE_KINDS.includes(k) ? 4 : 2, D.digits[k])]),
  ) as Record<DigitKind, number>;
  return {
    digits,
    price: oneOf(PRICE_MODES, r['price'], D.price),
    priceDigits: whole(r['priceDigits'], 8, D.priceDigits),
    rounding: oneOf(ROUNDINGS, r['rounding'], D.rounding),
    grouping: oneOf(GROUPINGS, r['grouping'], D.grouping),
    negative: oneOf(NEGATIVES, r['negative'], D.negative),
    plus: r['plus'] !== false,
    compact: oneOf(COMPACTS, r['compact'], D.compact),
    zero: oneOf(ZEROS, r['zero'], D.zero),
    colorGains: r['colorGains'] !== false,
  };
}

/** The settings `format` writes with: set by the settings store (at start and on each change). */
let numbers: NumberSettings = NUMBER_DEFAULTS;

export function setNumberSettings(next: NumberSettings): void {
  numbers = next;
  cache.clear();
}

/** Settings › Currency (DEF2, ADR 0121; DEF5, ADR 0129): how each currency is written, where,
 *  and the currency of the totals kept in shekels. */
export const SHEKELS = ['₪', 'ILS', 'NIS'] as const;
export const DOLLARS = ['$', 'USD'] as const;
export const EUROS = ['€', 'EUR'] as const;
export const POUNDS = ['£', 'GBP'] as const;
export const PLACES = ['before', 'after'] as const;
export const HOMES = ['ILS', 'USD'] as const;
/** A London price in pence (Yahoo's GBp): written "1,234.50p", whatever the settings. */
export const PENCE = 'GBp';
export interface CurrencySettings {
  shekel: (typeof SHEKELS)[number];
  dollar: (typeof DOLLARS)[number];
  /** Before the number (₪1,234.00, today's) or after it with a space (1,234.00 ₪). */
  place: (typeof PLACES)[number];
  euro: (typeof EUROS)[number];
  pound: (typeof POUNDS)[number];
  /** A total kept in shekels is shown in dollars at its day's rate with USD (display only). */
  home: (typeof HOMES)[number];
  /** The other currency in brackets after a KPI card's total: ₪12,345.00 ($3,326.15). */
  brackets: boolean;
}
export const CURRENCY_DEFAULTS: CurrencySettings = {
  shekel: '₪',
  dollar: '$',
  place: 'before',
  euro: '€',
  pound: '£',
  home: 'ILS',
  brackets: false,
};

/** Only well-formed currency settings survive (from storage or the server); else the default. */
export function sanitizeCurrency(raw: unknown): CurrencySettings {
  const r = (typeof raw === 'object' && raw !== null ? raw : {}) as Record<string, unknown>;
  return {
    shekel: oneOf(SHEKELS, r['shekel'], CURRENCY_DEFAULTS.shekel),
    dollar: oneOf(DOLLARS, r['dollar'], CURRENCY_DEFAULTS.dollar),
    place: oneOf(PLACES, r['place'], CURRENCY_DEFAULTS.place),
    euro: oneOf(EUROS, r['euro'], CURRENCY_DEFAULTS.euro),
    pound: oneOf(POUNDS, r['pound'], CURRENCY_DEFAULTS.pound),
    home: oneOf(HOMES, r['home'], CURRENCY_DEFAULTS.home),
    brackets: r['brackets'] === true,
  };
}

let currency: CurrencySettings = CURRENCY_DEFAULTS;
export function setCurrencySettings(next: CurrencySettings): void {
  currency = next;
}

/** An amount while Hide amounts is on (QW5): always four dots, so its length says nothing. */
export const HIDDEN = '••••';
let hidden = false;
export function setAmountsHidden(next: boolean): void {
  hidden = next;
}
export const amountsHidden = (): boolean => hidden;

// Claude answers in the user's language, so the words are in Hebrew too, and in Markdown (`**`).
const NUMBER = String.raw`\d[\d,.\u202f]*(?<=\d)(?:[KMBT](?!\p{L})| ?(?:bn|mn|thousand|[mbt]r?illion|אלף|מיליון|מיליארד)(?!\p{L}))?`;
const SIGN = String.raw`(?:[₪$€£]|(?<!\p{L})(?:ILS|NIS|USD|EUR|GBP|shekels?|dollars?|euros?|pounds?|ש["״'׳]*ח|שקל(?:ים)?|דולר(?:ים)?|אירו|יורו)(?!\p{L}))`;
const GAP = String.raw`\** ?\**`;
/** The amounts in a sentence: a number beside its currency (a dividend "a share" is the market's;
 *  a sign between two numbers may be of either, so both go), a number of units or shares, and the
 *  units a trade's words name ("bought 12 AAPL"). */
const AMOUNTS = new RegExp(
  [
    String.raw`[−+]?${SIGN}${GAP}${NUMBER}(?! (?:a|per) (?:share|unit)\b)(?![\d,.]*\d)`,
    String.raw`[−+]?${NUMBER}${GAP}${SIGN}\** \**${NUMBER}(?![\d,.]*\d|[/-]\d)`,
    String.raw`[−+]?${NUMBER}${GAP}${SIGN}(?!\**\d)`,
    String.raw`${NUMBER}(?=\** (?:units?|shares?|held|have vested|מני(?:ה|ות)|יחיד(?:ה|ות))(?!\p{L}))`,
    String.raw`(?<=(?<!\p{L})(?:bought|bought back|sold|sold short|selling|קנ\p{L}*|מכר\p{L}*) \**)${NUMBER}(?=\** )`,
  ].join('|'),
  'giu',
);

/** A sentence written elsewhere (a message, the chat's) with its amounts hidden too while Hide
 *  amounts is on; the backend's goes through `datesIn`, which does this. */
export function amountsIn(text: string): string {
  // The Markdown's stars stay, so its pairs do.
  return hidden ? text.replace(AMOUNTS, (at) => at.replace(/[^*]*\d[^*]*/g, HIDDEN)) : text;
}

/** A field's `data-amount`: it holds an amount of the user's, dots until it is edited while Hide
 *  amounts is on (global.css); an empty one says nothing. */
export const amountMark = (value: string | number): '' | undefined =>
  String(value).trim() === '' ? undefined : '';

/** Whether `unit` is a currency: a field with it holds an amount. */
export const isCurrency = (unit: string | undefined): boolean =>
  [SHEKELS, DOLLARS, EUROS, POUNDS].some((all) => (all as readonly string[]).includes(unit ?? ''));

/** A currency's sign as Settings › Currency writes it (a field's unit too); any other unit as
 *  it is. */
export function moneySign(given: string): string {
  const signs: [readonly string[], string][] = [
    [SHEKELS, currency.shekel],
    [DOLLARS, currency.dollar],
    [EUROS, currency.euro],
    [POUNDS, currency.pound],
  ];
  return signs.find(([all]) => all.includes(given))?.[1] ?? given;
}

/** Whether `given` is a shekel sign (a total Settings › Currency may show in dollars). */
function isShekel(given: string | undefined): boolean {
  return (SHEKELS as readonly string[]).includes(given ?? '');
}

/** `body` with its currency sign, in the set sign and place (a code is spaced: ILS 1.00). */
function money(body: string, given: string): string {
  if (given === PENCE) return `${body}p`;
  const sign = moneySign(given);
  if (sign === '') return body;
  if (currency.place === 'after') return `${body} ${sign}`;
  return /^[A-Z]+$/i.test(sign) ? `${sign} ${body}` : `${sign}${body}`;
}

export interface FormatOptions {
  /** "+" on a positive value (a change, a return, a P&L). */
  signed?: boolean;
  /** A price's digits: its symbol's tick (`SymbolInfo.decimals`, 0–8). */
  decimals?: number;
  /** A money kind's sign before the number: '₪' or '$' (or a code); none by default. */
  currency?: string | undefined;
  /** A crypto quantity: up to 4 significant digits instead of 2 decimals. */
  crypto?: boolean;
  /** A shekel total's day's rate, ₪ per $ (the caller's; `format` looks none up): the total is
   *  shown in the home currency, and with `brackets` the other one after it. */
  rate?: number | null | undefined;
  /** A KPI card's total: the other currency in brackets when Settings › Currency says so. */
  brackets?: boolean;
  /** Whether Hide amounts hides it (QW5): money and quantities unless false (a market price, a
   *  sample), any other kind only with true (whole units, a count). */
  yours?: boolean;
}

const MINUS = '−';
/** A narrow no-break space: a thousands separator that never breaks a number in two. */
const THIN = ' ';
/** The formatters of the current settings, by what else shapes one (cleared on a change). */
const cache = new Map<string, Intl.NumberFormat>();

function formatter(kind: FormatKind, value: number, opts: FormatOptions): Intl.NumberFormat {
  const compact = isCompact(kind, value, opts);
  const key = `${kind}|${String(opts.decimals)}|${String(opts.signed)}|${String(opts.crypto)}|${String(compact)}`;
  let f = cache.get(key);
  if (f === undefined) {
    f = new Intl.NumberFormat('en-US', options(kind, compact, opts));
    cache.set(key, f);
  }
  return f;
}

/** A price's digits: the symbol's tick, or the fixed price digits when Settings says so. */
export function priceDigits(decimals: number): number {
  return numbers.price === 'fixed' ? numbers.priceDigits : decimals;
}

/** Volume always; money, numbers, quantities and counts from the set size (not crypto). */
function isCompact(kind: FormatKind, value: number, opts: FormatOptions): boolean {
  const compactKind =
    kind === 'money' || kind === 'number' || kind === 'quantity' || kind === 'count';
  const crypto = kind === 'quantity' && opts.crypto === true;
  return (
    kind === 'volume' ||
    (compactKind && !crypto && Math.abs(value) >= COMPACT_FROM[numbers.compact])
  );
}

function options(
  kind: FormatKind,
  compact: boolean,
  opts: FormatOptions,
): Intl.NumberFormatOptions {
  const n = numbers;
  const base: Intl.NumberFormatOptions = {
    roundingMode: n.rounding,
    signDisplay: opts.signed === true && n.plus ? 'exceptZero' : 'negative',
    ...(n.grouping === 'none' ? { useGrouping: false } : {}),
  };
  if (compact || kind === 'volume') {
    return { ...base, notation: 'compact', maximumFractionDigits: 2 };
  }
  if (kind === 'quantity' && opts.crypto === true) return { ...base, maximumSignificantDigits: 4 };
  const digits =
    kind === 'price'
      ? priceDigits(opts.decimals ?? 2)
      : kind === 'count'
        ? 0
        : n.digits[kind === 'fraction' ? 'percent' : kind];
  return { ...base, minimumFractionDigits: digits, maximumFractionDigits: digits };
}

/** A number as the app shows it; see the module's comment. */
export function format(
  value: number | null | undefined,
  kind: FormatKind,
  opts: FormatOptions = {},
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  if (hidden && (opts.yours ?? (kind === 'money' || kind === 'quantity'))) return HIDDEN;
  const { rate, brackets, ...plain } = opts;
  if (kind === 'money' && isShekel(opts.currency) && rate != null && rate > 0) {
    const shekels = format(value, kind, plain);
    const dollars = format(value / rate, kind, { ...plain, currency: '$' });
    const [main, other] = currency.home === 'USD' ? [dollars, shekels] : [shekels, dollars];
    return brackets === true && currency.brackets ? `${main} (${other})` : main;
  }
  const shown = kind === 'fraction' ? value * 100 : value;
  const text =
    value === 0 && numbers.zero === 'bare' ? '0' : formatter(kind, value, opts).format(shown);
  const negative = text.startsWith('-');
  const plus = text.startsWith('+');
  const digits = negative || plus ? text.slice(1) : text;
  const body = numbers.grouping === 'space' ? digits.replaceAll(',', THIN) : digits;
  const unit = kind === 'percent' || kind === 'fraction' ? '%' : kind === 'bps' ? ' bps' : '';
  const written =
    kind === 'money' ? money(`${body}${unit}`, opts.currency ?? '') : `${body}${unit}`;
  if (negative) return numbers.negative === 'parens' ? `(${written})` : `${MINUS}${written}`;
  return plus ? `+${written}` : written;
}

/**
 * A gain or a loss as it is shown in its colour (a Kpi's `tone`, a cell's `data-dir`, a change):
 * with "Red only" and the colours on, its minus is dropped, the colour says it.
 */
export function inColor(text: string): string {
  return numbers.negative === 'red' && numbers.colorGains ? text.replaceAll(MINUS, '') : text;
}

/** A price at its symbol's tick, to store or to type: a number, not display text. */
export const atTick = (price: number, decimals: number): number => Number(price.toFixed(decimals));

/** A computed number to copy: whole, without the noise of its last binary digits
 *  (0.1 + 0.2 is 0.3). */
export const toCopy = (value: number): string => String(Number(value.toPrecision(14)));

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
  return `${format(n, 'count')} ${word}${n === 1 ? '' : 's'}`;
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
  const say = (n: number) => groupThousands(String(n)).replace('-', MINUS);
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
/** A field's content; a year is written without a thousands separator (2016). */
export type NumberKind = 'money' | 'quantity' | 'price' | 'percent' | 'count' | 'year';

/** The widest value each kind shows whole, grouped as the field shows it. */
export const KIND_WIDEST: Record<NumberKind, string> = {
  money: '1,000,000,000',
  quantity: '1,000,000,000',
  price: '123,456.78',
  percent: '-100.25',
  count: '1,000,000',
  year: '2026',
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
