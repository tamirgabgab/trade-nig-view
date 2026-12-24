import vectors from './formatVectors.json';
import {
  amountMark,
  amountsIn,
  direction,
  format,
  HIDDEN,
  isCurrency,
  setAmountsHidden,
  formatChange,
  formatPercent,
  formatPrice,
  formatSigned,
  formatVolume,
  inColor,
  plural,
  NUMBER_DEFAULTS,
  priceDigits,
  ROUNDINGS,
  sanitizeNumbers,
  setNumberSettings,
  setCurrencySettings,
  sanitizeCurrency,
  CURRENCY_DEFAULTS,
  WIDE_KINDS,
  type FormatKind,
  type FormatOptions,
  type NumberSettings,
  type Rounding,
} from './formatNumber.ts';

afterEach(() => {
  setNumberSettings(NUMBER_DEFAULTS);
  setCurrencySettings(CURRENCY_DEFAULTS);
  setAmountsHidden(false);
});

const use = (patch: Partial<NumberSettings>) => {
  setNumberSettings({ ...NUMBER_DEFAULTS, ...patch });
};

/**
 * The scalar model of `format` (UX4, DEF1): the double's shortest decimal (`String(x)`, what a
 * person reads; ICU rounds it, not the binary value), rounded by `mode` with integers, grouped by
 * hand. |x| in [1e-3, 1e9] has no exponent.
 */
function model(x: number, digits: number, signed = false, mode: Rounding = 'halfExpand'): string {
  const exact = String(Math.abs(x));
  const [int = '0', frac = ''] = exact.split('.');
  const scaled = BigInt(int + frac.slice(0, digits).padEnd(digits, '0'));
  const rest = frac.slice(digits);
  const first = Number(rest[0] ?? '0');
  const more = /[1-9]/.test(rest.slice(1));
  const odd = scaled % 2n === 1n;
  const up = {
    halfExpand: first >= 5,
    halfEven: first > 5 || (first === 5 && (more || odd)),
    ceil: x > 0 && /[1-9]/.test(rest),
    floor: x < 0 && /[1-9]/.test(rest),
    trunc: false,
  }[mode];
  const rounded = scaled + (up ? 1n : 0n);
  const text = rounded.toString().padStart(digits + 1, '0');
  const whole = text.slice(0, text.length - digits);
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  const body = digits > 0 ? `${grouped}.${text.slice(-digits)}` : grouped;
  const sign = rounded === 0n ? '' : x < 0 ? '−' : signed ? '+' : '';
  return sign + body;
}

describe('format (UX4)', () => {
  it('writes each kind with its digits, sign and unit', () => {
    expect(format(12.5, 'price')).toBe('12.50');
    expect(format(0.0812, 'price', { decimals: 4 })).toBe('0.0812');
    expect(format(-1.9, 'percent')).toBe('−1.90%');
    expect(format(0.019, 'fraction')).toBe('1.90%');
    expect(format(0.0841, 'fraction', { signed: true })).toBe('+8.41%');
    expect(format(12345, 'money', { currency: '₪' })).toBe('₪12,345.00');
    expect(format(-340000, 'money', { currency: '₪', signed: true })).toBe('−₪340,000.00');
    expect(format(300000, 'money', { currency: '$', signed: true })).toBe('+$300,000.00');
    expect(format(1.2345, 'ratio')).toBe('1.23');
    expect(format(12.5, 'bps')).toBe('12.50 bps');
    expect(format(0.0042, 'stat')).toBe('0.004');
    expect(format(3.7124, 'fx')).toBe('3.712');
    expect(format(47.2895, 'quantity')).toBe('47.29');
    expect(format(0.012345, 'quantity', { crypto: true })).toBe('0.01235');
    expect(format(1234567, 'count')).toBe('1,234,567');
    expect(format(62_350_000, 'volume')).toBe('62.35M');
  });

  it('rounds half away from zero on the decimal a person reads, unlike toFixed', () => {
    expect(format(2.345, 'number')).toBe('2.35');
    expect(format(-2.345, 'number')).toBe('−2.35');
    expect(format(0.125, 'percent')).toBe('0.13%');
    expect(format(1.005, 'number')).toBe('1.01'); // (1.005).toFixed(2) is "1.00"
  });

  it('gives no sign to a value that rounds to zero', () => {
    expect(format(-0.001, 'percent')).toBe('0.00%');
    expect(format(-0, 'money', { currency: '₪' })).toBe('₪0.00');
    expect(format(0.001, 'number', { signed: true })).toBe('0.00');
  });

  it('writes a missing value as a dash', () => {
    expect(format(null, 'price')).toBe('—');
    expect(format(undefined, 'percent')).toBe('—');
    expect(format(Number.NaN, 'money')).toBe('—');
    expect(format(Infinity, 'ratio')).toBe('—');
  });

  it('matches the scalar model for every digit count, sign and rounding mode', () => {
    // A seeded generator (mulberry32): 5,000 draws over 12 decades, both signs, 0 to 8 digits.
    let seed = 20261205;
    const next = () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    for (const mode of ROUNDINGS) {
      use({ rounding: mode });
      for (let i = 0; i < 2000; i += 1) {
        const x = (next() < 0.5 ? -1 : 1) * 10 ** (next() * 12 - 3);
        // Halves often: a value cut to digits + 1 decimals ending in 5.
        const sharp = next() < 0.3;
        const digits = Math.floor(next() * 9);
        const v = sharp ? Number(`${x.toFixed(digits)}5`) : x;
        const signed = next() < 0.5;
        expect(format(v, 'price', { decimals: digits, signed }), `${mode} ${String(v)}`).toBe(
          model(v, digits, signed, mode),
        );
      }
    }
  });

  it('keeps every decimal kind at most 2 digits, but the exceptions', () => {
    const wild = sanitizeNumbers({ digits: { percent: 4, money: 3, stat: 4, fx: 5 } });
    expect(wild.digits.percent).toBe(2);
    expect(wild.digits.money).toBe(2);
    expect(wild.digits.stat).toBe(4);
    expect(wild.digits.fx).toBe(3);
    for (const [kind, digits] of Object.entries(NUMBER_DEFAULTS.digits)) {
      if (!WIDE_KINDS.some((k) => k === kind)) expect(digits).toBeLessThanOrEqual(2);
    }
  });
});

describe('format with Settings › Numbers (DEF1)', () => {
  it('passes the vectors the backend passes too', () => {
    for (const v of vectors) {
      // The vectors carry the settings document's names (snake_case), as the backend reads them.
      const doc: Record<string, unknown> = v.settings;
      setNumberSettings(
        sanitizeNumbers({
          ...NUMBER_DEFAULTS,
          ...doc,
          priceDigits: doc['price_digits'],
          colorGains: doc['color_gains'],
        }),
      );
      setCurrencySettings(sanitizeCurrency('currency' in v ? v.currency : {}));
      expect(
        format(v.value, v.kind as FormatKind, v.opts as FormatOptions),
        JSON.stringify(v),
      ).toBe(v.text);
    }
  });

  it('writes each kind with its own digits', () => {
    use({ digits: { ...NUMBER_DEFAULTS.digits, percent: 0, money: 1, stat: 4 } });
    expect(format(1.9, 'percent')).toBe('2%');
    expect(format(0.019, 'fraction')).toBe('2%');
    expect(format(12.25, 'money', { currency: '$' })).toBe('$12.3');
    expect(format(0.00421, 'stat')).toBe('0.0042');
    expect(format(1.234, 'ratio')).toBe('1.23');
  });

  it('writes a price by its tick or with the fixed digits', () => {
    expect(priceDigits(5)).toBe(5);
    use({ price: 'fixed', priceDigits: 3 });
    expect(priceDigits(5)).toBe(3);
    expect(format(1.308094, 'price', { decimals: 5 })).toBe('1.308');
    expect(format(12, 'price')).toBe('12.000');
  });

  it('groups thousands with a comma, a narrow space or nothing', () => {
    use({ grouping: 'space' });
    expect(format(1234567.891, 'number')).toBe('1\u202f234\u202f567.89');
    use({ grouping: 'none' });
    expect(format(-1234567.891, 'money', { currency: '₪' })).toBe('−₪1234567.89');
  });

  it('writes a negative number with a minus or brackets; red only drops it where coloured', () => {
    use({ negative: 'parens' });
    expect(format(-1234, 'money', { currency: '₪' })).toBe('(₪1,234.00)');
    expect(format(-1.9, 'percent', { signed: true })).toBe('(1.90%)');
    expect(format(1.9, 'percent', { signed: true })).toBe('+1.90%');
    use({ negative: 'red' });
    expect(format(-1.9, 'percent')).toBe('−1.90%');
    expect(inColor(format(-1.9, 'percent'))).toBe('1.90%');
    expect(inColor(format(1.9, 'percent', { signed: true }))).toBe('+1.90%');
    use({ negative: 'red', colorGains: false });
    expect(inColor(format(-1.9, 'percent'))).toBe('−1.90%');
    use({ negative: 'minus' });
    expect(inColor(format(-1.9, 'percent'))).toBe('−1.90%');
  });

  it('drops "+" when it is off', () => {
    use({ plus: false });
    expect(format(0.77, 'percent', { signed: true })).toBe('0.77%');
    expect(format(-0.77, 'percent', { signed: true })).toBe('−0.77%');
  });

  it('writes large money, numbers, quantities and counts compact from the set size', () => {
    use({ compact: '1M' });
    expect(format(1_234_567, 'money', { currency: '$' })).toBe('$1.23M');
    expect(format(999_999, 'count')).toBe('999,999');
    expect(format(-2_500_000, 'count')).toBe('−2.5M');
    expect(format(1_234_567, 'percent')).toBe('1,234,567.00%');
    expect(format(1_234_567, 'quantity', { crypto: true })).toBe('1,235,000');
    use({ compact: '10K' });
    expect(format(12_345, 'number')).toBe('12.35K');
  });

  it('writes zero bare when asked; a value that only rounds to zero keeps its digits', () => {
    use({ zero: 'bare' });
    expect(format(0, 'money', { currency: '₪' })).toBe('₪0');
    expect(format(0, 'fraction')).toBe('0%');
    expect(format(0.001, 'number')).toBe('0.00');
  });

  it('keeps only well-formed settings', () => {
    expect(sanitizeNumbers(undefined)).toEqual(NUMBER_DEFAULTS);
    expect(sanitizeNumbers({ rounding: 'up', grouping: ';', priceDigits: 9, plus: 0 })).toEqual(
      NUMBER_DEFAULTS,
    );
  });
});

describe('Hide amounts (QW5, ADR 0254)', () => {
  it('writes money and quantities as dots, whatever their size, sign or brackets', () => {
    setAmountsHidden(true);
    expect(format(0, 'money')).toBe(HIDDEN);
    expect(format(-1234.5, 'money', { currency: '₪', signed: true })).toBe(HIDDEN);
    expect(format(5000, 'money', { currency: '₪', rate: 3.7, brackets: true })).toBe(HIDDEN);
    expect(format(0.0123, 'quantity', { crypto: true })).toBe(HIDDEN);
    expect(format(12, 'count', { yours: true })).toBe(HIDDEN);
    setAmountsHidden(false);
    expect(format(12, 'count', { yours: true })).toBe('12');
  });

  it('leaves prices, percents, counts and what is not the user’s', () => {
    setAmountsHidden(true);
    expect(format(189.2, 'price', { decimals: 2 })).toBe('189.20');
    expect(format(4.2, 'percent')).toBe('4.20%');
    expect(format(7, 'count')).toBe('7');
    expect(format(0.24, 'money', { currency: '$', yours: false })).toBe('$0.24');
    expect(format(null, 'money')).toBe('—');
  });

  it.each([
    ['A plan of ₪1,234.50 a month', 'A plan of •••• a month'],
    [
      'The loss at the stop, −$250.00, is above $200.00',
      'The loss at the stop, ••••, is above ••••',
    ],
    ['above ILS 1,000 and 2,000 ₪ (+$3.5K).', 'above •••• and •••• (••••).'],
    ['Only 12.5 units of AAPL are held', 'Only •••• units of AAPL are held'],
    [
      'Selling 30 AAPL on 01/02/2026 is more than the 10 held then',
      'Selling •••• AAPL on 01/02/2026 is more than the •••• held then',
    ],
    ['40 units sold, but only 25 have vested', '•••• units sold, but only •••• have vested'],
    ['bought 12 AAPL at 189.20 (signal)', 'bought •••• AAPL at 189.20 (signal)'],
    ['sold short 1,200 TSLA at 250.00', 'sold short •••• TSLA at 250.00'],
    ['The tax of 2026 ₪1,234.50 is due', 'The tax of 2026 •••• is due'],
    ['from 100 $ to 5,000 $', 'from •••• to ••••'],
    ['In 2025 $ 3,400 was paid', 'In •••• was paid'], // whose sign it is, is not known
    ['Paid 1,000 ₪ 12/05/2026', 'Paid •••• 12/05/2026'],
    ['worth $1.2 million, or 12,500 shekels', 'worth ••••, or ••••'],
    ['**12** shares worth ₪**5,000**', '**••••** shares worth ₪**••••**'],
    ['שווי התיק 412,500 ש"ח, 120 מניות AAPL', 'שווי התיק ••••, •••• מניות AAPL'],
    ['קנית 12 AAPL ב-1.5 מיליון דולר', 'קנית •••• AAPL ב-••••'],
  ])('hides the amounts of a sentence: %s', (text, hidden) => {
    expect(amountsIn(text)).toBe(text);
    setAmountsHidden(true);
    expect(amountsIn(text)).toBe(hidden);
  });

  it.each([
    'AAPL dividend $0.24 a share, up 4.20% in 12 months',
    'SMA(20) crossed above 189.20 on 2026-01-05 at 16:30, 3 bars ago',
    'Reward:risk is 1.50, under the minimum 2.00; sold in 2026',
    'ה-RSI של AAPL ירד ל-28.40 ב-12/05/2026, אחרי 3 ימים',
  ])('leaves a sentence with no amount of the user’s: %s', (text) => {
    setAmountsHidden(true);
    expect(amountsIn(text)).toBe(text);
  });

  it('marks a field that holds an amount', () => {
    expect([amountMark('12'), amountMark(0), amountMark(' ')]).toEqual(['', '', undefined]);
    expect(['₪', '$', 'ILS', '%', undefined].map(isCurrency)).toEqual([
      true,
      true,
      true,
      false,
      false,
    ]);
  });
});

describe('number formatting helpers', () => {
  it('counts a noun with the thousands separator (NT5)', () => {
    expect(plural(1, 'occurrence')).toBe('1 occurrence');
    expect(plural(1300, 'occurrence')).toBe('1,300 occurrences');
  });

  it('formats prices with fixed decimals and separators', () => {
    expect(formatPrice(6910.39, 2)).toBe('6,910.39');
    expect(formatPrice(1.308094, 5)).toBe('1.30809');
    expect(formatPrice(342.5, 2)).toBe('342.50');
  });

  it('formats percents with two decimals', () => {
    expect(formatPercent(-1.9)).toBe('−1.90%');
    expect(formatPercent(26.2)).toBe('26.20%');
  });

  it('classifies direction', () => {
    expect(direction(1)).toBe('up');
    expect(direction(-0.01)).toBe('down');
    expect(direction(0)).toBe('flat');
    expect(direction(null)).toBe('flat');
  });

  it('formats volume compactly', () => {
    expect(formatVolume(950)).toBe('950');
    expect(formatVolume(62_350_000)).toBe('62.35M');
    expect(formatVolume(1_234_567_890)).toBe('1.23B');
    expect(formatVolume(45_000)).toBe('45K');
  });

  it('adds a plus sign to positive values only', () => {
    expect(formatSigned(0.38, 2)).toBe('+0.38');
    expect(formatSigned(-6.65, 2)).toBe('−6.65');
    expect(formatSigned(0, 2)).toBe('0.00');
    expect(formatChange(0.18, 0.77, 2)).toBe('+0.18 (+0.77%)');
  });
});
