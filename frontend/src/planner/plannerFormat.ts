import { format } from '../components/formatNumber.ts';

/** Shekels with their agorot (UX4): `₪12,345.00`, `−₪12,345.00`; a dash for none. */
export const shekels = (value: number | null | undefined) =>
  format(value, 'money', { currency: '₪' });

/** A total on a summary card (DEF5): in Settings › Currency's home currency at the run's last
 *  rate (₪ per $), the other one in brackets when Settings says so; shekels with no rate. */
export const cardShekels = (value: number | null | undefined, rate: number | null | undefined) =>
  format(value, 'money', { currency: '₪', rate, brackets: true });

/** Where a run's dollar rate came from (DEF5), for a card's note, with the last day's rate the
 *  cards' other currency uses; none when it used no dollar. */
export function fxSourceNote(
  source: 'boi' | 'yahoo' | 'official' | null | undefined,
  rate?: number | null,
): string | undefined {
  if (source == null) return undefined;
  const name =
    source === 'official'
      ? 'the Bank of Israel’s official rate'
      : source === 'boi'
        ? 'the Bank of Israel (Yahoo after its last day)'
        : 'Yahoo (the Bank of Israel before its first day)';
  const last = rate == null ? '' : `; the totals in dollars at the last day’s ${fx(rate)} ₪/$`;
  return `Dollar rate: ${name}${last}`;
}

/** A fraction as a percentage (`0.0712` → `7.12%`); a dash for null. */
export const percent = (value: number | null | undefined) => format(value, 'fraction');

/** A price; a dash for none. */
export const price = (value: number | null | undefined) => format(value, 'price');

/** The ₪/$ exchange rate: 3 decimals (`3.654`). */
export const fx = (value: number) => format(value, 'fx');

/** A difference of two rates in percentage points, signed: `+1.32`, `−0.80`, and `0.00`. */
export const points = (value: number) => format(value * 100, 'number', { signed: true });

/** A difference of two yearly returns under their number (UI1): `+1.32 points`. */
export const ratePoints = (value: number) => `${points(value)} points`;

/** A change in shekels with its sign: `+₪300,000.00`, `−₪340,000.00`; nothing stays `₪0.00`.
 *  With a run's rate (₪ per $), in Settings › Currency's home currency, as `cardShekels`. */
export const signedShekels = (value: number | null | undefined, rate?: number | null) =>
  format(value, 'money', { currency: '₪', signed: true, rate });

/** A share as a percentage: `10.00%`, `7.50%`. */
export const plainPercent = (fraction: number) => format(fraction, 'fraction');

/** A number of years: whole ones with no point (`30`), a part of one with two digits (`2.50`). */
export const yearsNumber = (value: number) =>
  format(value, Number.isInteger(value) ? 'count' : 'number');

/** An option's name inside a sentence: `Apartment A` → `apartment A`. */
export const inline = (name: string) => name.charAt(0).toLowerCase() + name.slice(1);

/** How long a plan of `months` is, in words: `30 years`, `7 months`. */
export const span = (months: number) => {
  const [count, unit] = months % 12 === 0 ? [months / 12, 'year'] : [months, 'month'];
  return `${String(count)} ${unit}${count === 1 ? '' : 's'}`;
};
