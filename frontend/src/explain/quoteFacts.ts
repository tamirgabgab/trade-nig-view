import { sourceLabel } from '../api/bars.ts';
import type { Fact } from '../api/explain.ts';
import type { Quote, SymbolInfo } from '../api/market.ts';
import { formatClock, localDate } from '../components/formatClock.ts';
import { localToday } from '../components/lessonsView.ts';
import { isMarketOpen } from '../components/marketHours.ts';
import { daysUntil } from '../components/useChartMarks.ts';

/** A close this many days old has no newer one (the ledger's `STALE_DAYS`). */
const STALE_DAYS = 7;

/** Why a quote is not of now; undefined: it is. */
function markOf(quote: Quote): string | undefined {
  if (quote.liveAt !== null || quote.time === null) return undefined;
  if (quote.stale) return 'Old: its refresh failed, so it is the last one saved';
  return daysUntil(localToday(), quote.time) > STALE_DAYS
    ? 'Old: there is no newer close'
    : undefined;
}

/** A symbol's price and its change taken apart (WV8), from the quote on screen. */
export function quoteFacts(
  info: SymbolInfo,
  quote: Quote,
  timeZone: string,
): { last?: Fact; change?: Fact; percent?: Fact | undefined } {
  const { last, previous, change, changePct, liveAt } = quote;
  if (last === null) return {};
  const price = { kind: 'price', currency: info.currency, decimals: info.decimals } as const;
  const link = { to: 'chart', id: info.symbol } as const;
  const bars =
    quote.source === null ? 'The saved daily bars' : sourceLabel(quote.source, info.type);
  const mark = markOf(quote);
  const clock = new Date();
  // Today's daily bar while its market is open: its price still moves.
  const forming =
    quote.time === localDate(clock.getTime() / 1000, info.timezone) && isMarketOpen(info, clock);
  const trade = info.type === 'crypto' ? 'Alpaca crypto' : 'IEX';
  const now: Fact = {
    ...price,
    label: liveAt !== null ? 'Last trade' : forming ? 'Last price' : 'Last close',
    value: last,
    source:
      liveAt === null
        ? `${bars}${forming ? ', the session so far' : ''}`
        : `${trade}, live, at ${formatClock(new Date(liveAt * 1000), timeZone)}`,
    ...(liveAt === null && { day: quote.time }),
    ...(mark !== undefined && { mark }),
    link,
  };
  if (previous === null || change === null) return { last: now };
  const before: Fact = {
    ...price,
    label: 'The close before it',
    value: previous,
    source: bars,
    day: quote.previousTime,
    link,
  };
  const made: Fact = {
    ...price,
    label: `Change of ${info.display}`,
    value: change,
    how: 'difference',
    parts: [now, before],
    signed: true,
  };
  const percent: Fact | undefined =
    changePct === null
      ? undefined
      : {
          label: `Change of ${info.display}, percent`,
          value: changePct,
          kind: 'percent',
          how: 'percent',
          parts: [made, before],
          signed: true,
        };
  return { last: now, change: made, percent };
}
