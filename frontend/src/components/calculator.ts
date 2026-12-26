import type { SymbolInfo } from '../api/market.ts';
import { isPair } from '../api/synthetic.ts';
import { DOLLARS, SHEKELS } from './formatNumber.ts';

/**
 * Ctrl+K's calculator (WV3, ADR 0263). A text is read by the small grammar below and worked out
 * from its tree: it is never run as code.
 *
 *     calculation := sum [("in" | "to") currency] ["="]
 *     sum     := product {("+" | "-") product}          a + b%  is  a × (1 + b/100)
 *     product := signed {("*" | "/" | "of") signed}      "of" only after a percent: 15% of 2400
 *     signed  := ["-" | "+"] signed | power
 *     power   := percent ["^" signed]
 *     percent := atom ["%"]
 *     atom    := [currency] (number | "(" sum ")") [currency] | symbol
 *
 * A symbol is its last price, in its currency; an index and an exchange rate are plain numbers.
 */
type Op = '+' | '-' | '*' | '/' | '^';
type Node =
  | { kind: 'number'; value: number }
  | { kind: 'symbol'; symbol: string }
  | { kind: 'percent'; of: Node }
  | { kind: 'minus'; of: Node }
  | { kind: 'money'; of: Node; currency: string }
  | { kind: 'op'; op: Op; a: Node; b: Node };

export interface Calculation {
  tree: Node;
  /** The currency asked for with "in" or "to". */
  into: string | null;
  /** The symbols whose last price it reads, each once. */
  symbols: string[];
}

/** An amount, or a plain number (`currency` null). */
export interface Amount {
  value: number;
  currency: string | null;
}

/** Longer texts are not a calculation. */
const MAX_LENGTH = 200;
const NUMBER = /^(?:\d{1,3}(?:[,\u202f]\d{3})+(?:\.\d+)?|\d+(?:\.\d*)?|\.\d+)/;
/** What ends a word: so "in" is not read inside "index", nor T inside TSLA. */
const WORD = /[\p{L}\p{N}_]/u;
const CURRENCIES: readonly (readonly [code: string, words: readonly string[]])[] = [
  ['ILS', SHEKELS],
  ['USD', DOLLARS],
];

class NotACalculation extends Error {}

/** The names a symbol is typed by, longest first (BRK-B before a "BRK" minus "B"). A pair's name is
 *  a sum of its own (AAPL-MSFT): its two symbols are read, so 10*AAPL-MSFT stays 10*AAPL less MSFT. */
export function symbolWords(symbols: readonly SymbolInfo[]): (readonly [string, string])[] {
  return symbols
    .filter((s) => !isPair(s))
    .flatMap((s) =>
      [...new Set([s.symbol, s.display])].map((w) => [w.toUpperCase(), s.symbol] as const),
    )
    .sort((a, b) => b[0].length - a[0].length);
}

/** `text` as a calculation, or null: a search, an unfinished one, or a number or ticker alone. */
export function parseCalculation(
  text: string,
  words: readonly (readonly [string, string])[],
): Calculation | null {
  if (text.length > MAX_LENGTH || !/[-+*/^%−×÷]|\s(?:in|to)\s/i.test(text)) return null;
  const rest = text.toUpperCase().replaceAll('−', '-').replaceAll('×', '*').replaceAll('÷', '/');
  let at = 0;
  let works = false; // an operator or a conversion: there is something to work out
  const symbols = new Set<string>();

  const skip = () => {
    while (/\s/.test(rest[at] ?? '')) at += 1;
  };
  const take = (what: string): boolean => {
    skip();
    if (!rest.startsWith(what, at)) return false;
    const end = at + what.length;
    if (WORD.test(what.at(-1) ?? '') && WORD.test(rest[end] ?? '')) return false;
    at = end;
    return true;
  };
  const currency = (): string | null =>
    CURRENCIES.find(([, signs]) => signs.some((s) => take(s)))?.[0] ?? null;

  function atom(): Node {
    const known = words.find(([word]) => take(word));
    if (known !== undefined) {
      symbols.add(known[1]);
      return { kind: 'symbol', symbol: known[1] };
    }
    const before = currency();
    let of: Node;
    if (take('(')) {
      of = sum();
      if (!take(')')) throw new NotACalculation();
    } else {
      skip();
      const digits = NUMBER.exec(rest.slice(at))?.[0];
      if (digits === undefined) throw new NotACalculation();
      at += digits.length;
      of = { kind: 'number', value: Number(digits.replaceAll(/[,\u202f]/g, '')) };
    }
    const sign = before ?? currency();
    return sign === null ? of : { kind: 'money', of, currency: sign };
  }
  function percent(): Node {
    const of = atom();
    return take('%') ? { kind: 'percent', of } : of;
  }
  function power(): Node {
    const a = percent();
    if (!take('^')) return a;
    works = true;
    return { kind: 'op', op: '^', a, b: signed() };
  }
  function signed(): Node {
    if (take('+')) return signed();
    if (!take('-')) return power();
    const of = signed();
    // −10% is a percent too: 100 + −10% is 90.
    return of.kind === 'percent'
      ? { kind: 'percent', of: { kind: 'minus', of: of.of } }
      : { kind: 'minus', of };
  }
  function product(): Node {
    let a = signed();
    for (;;) {
      const op = take('*') || (a.kind === 'percent' && take('OF')) ? '*' : take('/') ? '/' : null;
      if (op === null) return a;
      works = true;
      a = { kind: 'op', op, a, b: signed() };
    }
  }
  function sum(): Node {
    let a = product();
    for (;;) {
      const op = take('+') ? '+' : take('-') ? '-' : null;
      if (op === null) return a;
      works = true;
      a = { kind: 'op', op, a, b: product() };
    }
  }

  try {
    const tree = sum();
    let into: string | null = null;
    if (take('IN') || take('TO')) {
      into = currency();
      if (into === null) return null;
      works = true;
    }
    take('=');
    skip();
    return at === rest.length && works ? { tree, into, symbols: [...symbols] } : null;
  } catch (e) {
    if (e instanceof NotACalculation) return null;
    throw e;
  }
}

/** Why there is no result, in words for the screen. */
export class NoResult extends Error {}

const CODE_NAME: Record<string, string> = { ILS: '₪', USD: '$' };
const said = (code: string) => CODE_NAME[code] ?? code;

/**
 * The calculation's result. `priceOf`: a symbol's last price and currency; `rate`: ₪ per $, read
 * only where two currencies meet. Both throw `NoResult` when they have none.
 */
export function workOut(
  { tree, into }: Calculation,
  priceOf: (symbol: string) => Amount,
  rate: () => number,
): Amount {
  const converted = (x: Amount, to: string): Amount => {
    if (x.currency === to) return x;
    if (x.currency === null)
      throw new NoResult(`Say what the amount is in, for example 500$ in ₪.`);
    if (![x.currency, to].every((c) => c in CODE_NAME))
      throw new NoResult(`Only $ and ₪ are converted, not ${said(x.currency)}.`);
    return { value: to === 'ILS' ? x.value * rate() : x.value / rate(), currency: to };
  };
  /** Two amounts in one currency: the one asked for, or the only one there is. */
  const together = (a: Amount, b: Amount): [Amount, Amount] => {
    if (a.currency === null) return [{ ...a, currency: b.currency }, b];
    if (b.currency === null || a.currency === b.currency)
      return [a, { ...b, currency: a.currency }];
    if (into === null) {
      throw new NoResult(
        `${said(a.currency)} and ${said(b.currency)} together: add “in $” or “in ₪”.`,
      );
    }
    return [converted(a, into), converted(b, into)];
  };

  const of = (node: Node): Amount => {
    switch (node.kind) {
      case 'number':
        return { value: node.value, currency: null };
      case 'symbol':
        return priceOf(node.symbol);
      case 'percent': {
        const x = of(node.of);
        return { ...x, value: x.value / 100 };
      }
      case 'minus': {
        const x = of(node.of);
        return { ...x, value: -x.value };
      }
      case 'money': {
        const x = of(node.of);
        if (x.currency !== null)
          throw new NoResult(
            `That is in ${said(x.currency)} already: write “in” before the ${said(node.currency)}.`,
          );
        return { value: x.value, currency: node.currency };
      }
      case 'op':
        return worked(node.op, node);
    }
  };
  const worked = (op: Op, { a: left, b: right }: { a: Node; b: Node }): Amount => {
    const a = of(left);
    const b = of(right);
    if (op === '+' || op === '-') {
      const by = op === '+' ? 1 : -1;
      if (right.kind === 'percent') return { ...a, value: a.value * (1 + by * b.value) };
      const [x, y] = together(a, b);
      const value = x.value + by * y.value;
      // What binary fractions leave of 0.1 + 0.2 - 0.3 is not a result.
      const noise = 4 * Number.EPSILON * Math.max(Math.abs(x.value), Math.abs(y.value));
      return { value: Math.abs(value) <= noise ? 0 : value, currency: x.currency };
    }
    if (op === '^') {
      if (a.currency !== null || b.currency !== null)
        throw new NoResult('Only plain numbers are raised to a power.');
      return { value: a.value ** b.value, currency: null };
    }
    if (op === '*') {
      if (a.currency !== null && b.currency !== null)
        throw new NoResult(
          'An amount times an amount is not an amount: one of them must be plain.',
        );
      return { value: a.value * b.value, currency: a.currency ?? b.currency };
    }
    if (b.currency === null) return { value: a.value / b.value, currency: a.currency };
    if (a.currency === null) throw new NoResult('A plain number is not divided by an amount.');
    // A ratio of two amounts has no currency, so either one serves.
    return { value: a.value / converted(b, a.currency).value, currency: null };
  };

  const x = of(tree);
  const result = into === null ? x : converted(x, into);
  if (!Number.isFinite(result.value))
    throw new NoResult('No result: a division by zero, or a number too large.');
  return result;
}
