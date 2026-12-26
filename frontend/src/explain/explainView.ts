/** A fact in words (WV8): its number as the page writes it, how its parts make it, where it is
 *  from, and the whole step as a table to paste. */
import { sourceLabel } from '../api/bars.ts';
import type { Fact } from '../api/explain.ts';
import { formatDay } from '../components/calendar.ts';
import { format, plural, toCopy } from '../components/formatNumber.ts';

/** The rows a long sum shows before "Show all". */
export const LARGEST = 5;

export function factText(f: Fact): string {
  const signed = f.signed === true;
  const currency = f.currency ?? undefined;
  switch (f.kind) {
    case 'money':
      return format(f.value, 'money', { currency, signed });
    case 'price':
      return f.decimals === undefined
        ? format(f.value, 'money', { currency, signed, yours: false })
        : format(f.value, 'price', { decimals: f.decimals, signed });
    case 'rate':
      return format(f.value, 'fx');
    case 'percent':
      return format(f.value, 'percent', { signed });
    case 'share':
      return format(f.value, 'fraction');
    case 'quantity':
      return format(f.value, 'quantity');
    case 'factor':
      return format(f.value, 'number');
  }
}

/** What stands before each part but the first. */
export const OPERATORS: Partial<Record<NonNullable<Fact['how']>, string>> = {
  difference: '−',
  product: '×',
  quotient: '÷',
  percent: '÷',
};

export function howText({ how, rule, parts = [] }: Fact): string | null {
  const names = parts.map((p) => p.label);
  switch (how) {
    case undefined:
    case null:
      return null;
    case 'rule':
      return rule ?? null;
    case 'chain':
      return `${plural(parts.length, 'return')} compounded: (1 + the first) × (1 + the next) × … − 1`;
    case 'sum':
      return names.length <= 3 ? names.join(' + ') : `The sum of ${plural(names.length, 'row')}`;
    default:
      return names.join(` ${OPERATORS[how] ?? ''} `);
  }
}

/** Where a fact is from, and of which day. */
export const whereText = ({ source, provider, day }: Fact): string =>
  [source ?? (provider ? sourceLabel(provider) : null), day ? formatDay(day) : null]
    .filter((s) => s !== null)
    .join(', ');

/** `parts` of a sum or a chain as one row. */
function together(how: 'sum' | 'chain', parts: readonly Fact[], of: Fact): Fact {
  const value =
    how === 'sum'
      ? parts.reduce((s, p) => s + p.value, 0)
      : (parts.reduce((g, p) => g * (1 + p.value / 100), 1) - 1) * 100;
  return { ...of, label: `The other ${plural(parts.length, 'row')}`, value };
}

/** The rows shown: a long sum's largest and one for all the others, so that they still make it. */
export function rowsOf(fact: Fact, all: boolean): { rows: readonly Fact[]; rest: Fact | null } {
  const { how, parts = [] } = fact;
  if (all || (how !== 'sum' && how !== 'chain') || parts.length <= LARGEST + 1) {
    return { rows: parts, rest: null };
  }
  const sorted = [...parts].sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
  const of: Fact = { label: '', value: 0, kind: fact.kind, currency: fact.currency ?? null };
  return { rows: sorted.slice(0, LARGEST), rest: together(how, sorted.slice(LARGEST), of) };
}

/** The whole step at full precision, tab-separated: the number, how it is made, every part. */
export function copyOf(fact: Fact): string {
  const line = (f: Fact) =>
    [
      f.label,
      toCopy(f.value),
      f.kind === 'percent' ? '%' : (f.currency ?? ''),
      f.source ?? (f.provider ? sourceLabel(f.provider) : ''),
      f.day ?? '',
      f.mark ?? '',
    ].join('\t');
  const how = howText(fact);
  return [
    ['Number', 'Value', 'Unit', 'Source', 'Date', 'Note'].join('\t'),
    line(fact),
    ...(how === null ? [] : [`= ${how}`]),
    ...(fact.parts ?? []).map(line),
    ...(fact.notes ?? []),
  ].join('\n');
}
