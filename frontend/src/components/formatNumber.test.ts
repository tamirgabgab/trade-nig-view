import {
  DIGITS,
  direction,
  format,
  formatChange,
  formatPercent,
  formatPrice,
  formatSigned,
  formatVolume,
} from './formatNumber.ts';

/**
 * The scalar model of `format` (UX4): the double's shortest decimal (`String(x)`, what a person
 * reads; ICU rounds it, not the binary value), rounded half away from zero with integers, grouped
 * by hand. |x| in [1e-3, 1e9] has no exponent.
 */
function model(x: number, digits: number, signed = false): string {
  const exact = String(Math.abs(x));
  const [int = '0', frac = ''] = exact.split('.');
  const scaled = BigInt(int + frac.slice(0, digits).padEnd(digits, '0'));
  const next = Number(frac[digits] ?? '0');
  const rounded = scaled + (next >= 5 ? 1n : 0n);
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

  it('matches the scalar model for every digit count and sign', () => {
    // A seeded generator (mulberry32): 5,000 draws over 12 decades, both signs, 0 to 8 digits.
    let seed = 20261205;
    const next = () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    for (let i = 0; i < 5000; i += 1) {
      const x = (next() < 0.5 ? -1 : 1) * 10 ** (next() * 12 - 3);
      const digits = Math.floor(next() * 9);
      const signed = next() < 0.5;
      expect(format(x, 'price', { decimals: digits, signed })).toBe(model(x, digits, signed));
    }
  });

  it('keeps every decimal kind at most 2 digits, but the exceptions', () => {
    const exceptions = new Set(['stat', 'fx']);
    for (const [kind, digits] of Object.entries(DIGITS)) {
      if (!exceptions.has(kind)) expect(digits ?? 0).toBeLessThanOrEqual(2);
    }
  });
});

describe('number formatting helpers', () => {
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
