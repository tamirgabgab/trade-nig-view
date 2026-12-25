import { useMemo } from 'react';

import { RATE_SOURCES, useSettingsStatus } from '../api/dataSettings.ts';
import { liveTick, useLiveStore } from '../api/live.ts';
import { useLiveQuotes, useSymbols, type SymbolInfo } from '../api/market.ts';
import { isPair } from '../api/synthetic.ts';
import { formatDay } from './calendar.ts';
import { NoResult, parseCalculation, symbolWords, workOut, type Amount } from './calculator.ts';
import { format, moneySign, toCopy, withUnit } from './formatNumber.ts';
import { useDebounced } from './lab/useDebounced.ts';

/** A calculation's result: as shown, as copied, and the prices and the rate it used; or why there
 *  is none (yet). */
export type Answer = { shown: string; copy: string; used: string } | { why: string };

/** An index and an exchange rate have no currency of their own to add to. */
const PLAIN_TYPES = new Set(['index', 'forex']);
const NONE: readonly SymbolInfo[] = [];

function shownAmount({ value, currency }: Amount): string {
  // At two decimals a tiny result would read 0.00: its first digits instead.
  if (value !== 0 && Math.abs(value) < 0.01) {
    const digits = format(value, 'quantity', { crypto: true, yours: false });
    return withUnit(digits, currency === null ? '' : moneySign(currency));
  }
  // Typed numbers and market prices: Hide amounts has nothing of the user's to hide here.
  return currency === null
    ? format(value, 'number')
    : format(value, 'money', { currency, yours: false });
}

/** `text` worked out for Ctrl+K (WV3, ADR 0263), or null when it is not a calculation. A price is
 *  asked for once the typing rests: a quote puts its symbol at the head of the backfill queue. */
export function useCalculation(text: string): Answer | null {
  const symbols = useSymbols().data ?? NONE;
  const words = useMemo(() => symbolWords(symbols), [symbols]);
  const calculation = useMemo(() => {
    // A saved pair's own name (AAPL/MSFT) is that symbol, as BRK-B is.
    const typed = text.trim().toUpperCase();
    const pair = symbols.some(
      (s) => isPair(s) && [s.symbol, s.display].some((n) => n.toUpperCase() === typed),
    );
    return pair ? null : parseCalculation(text, words);
  }, [text, words, symbols]);
  const quotes = useLiveQuotes(useDebounced(calculation?.symbols ?? [], 250));
  const ticks = useLiveStore((s) => s.prices);
  const status = useSettingsStatus(calculation !== null);
  if (calculation === null) return null;

  const used: string[] = [];
  const priceOf = (symbol: string): Amount => {
    const info = symbols.find((s) => s.symbol === symbol);
    const name = info?.display ?? symbol;
    // By symbol: while the next ones load, the answer held is still the last ones'.
    const quote = quotes.data?.find((q) => q.symbol === symbol);
    if (quote === undefined && quotes.error === null)
      throw new NoResult(`Reading the price of ${name}…`);
    if (quote?.last == null) {
      throw new NoResult(
        quote?.pending === true
          ? `Reading the price of ${name}…`
          : `No price for ${name}: ${quote?.error ?? quotes.error?.message ?? 'none yet'}`,
      );
    }
    const currency = PLAIN_TYPES.has(info?.type ?? '') ? null : (info?.currency ?? 'USD');
    const price = format(quote.last, 'price', { decimals: info?.decimals ?? 2 });
    const live = liveTick(quote.time, ticks[symbol], quotes.dataUpdatedAt / 1000);
    const day = live?.day ?? quote.time;
    // At its own tick, with its currency's sign in front as money is written.
    const line = `${name} ${currency === null ? price : `${moneySign(currency)}${price}`}${day === null ? '' : ` on ${formatDay(day)}`}`;
    if (!used.includes(line)) used.push(line);
    return { value: quote.last, currency };
  };
  const rate = (): number => {
    const usd = status.data?.usd_ils;
    if (usd === undefined && status.error === null) throw new NoResult('Reading the ₪/$ rate…');
    if (usd == null) throw new NoResult('No ₪/$ rate yet: see Settings › Market data.');
    const line = `₪/$ ${format(usd.rate, 'fx')} on ${formatDay(usd.day)} (${RATE_SOURCES[usd.source]})`;
    if (!used.includes(line)) used.push(line);
    return usd.rate;
  };
  try {
    const result = workOut(calculation, priceOf, rate);
    return { shown: shownAmount(result), copy: toCopy(result.value), used: used.join(' · ') };
  } catch (e) {
    if (e instanceof NoResult) return { why: e.message };
    throw e;
  }
}
