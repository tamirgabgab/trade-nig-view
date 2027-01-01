import { marketDay, valueOf, type MarketGroup, type Returns } from '../api/markets.ts';

/** What a stock or a sector did over `period`; on the day, null for one behind or ahead of its
 *  market's session: it is not set against it. */
export function memberValue(groups: readonly MarketGroup[], period: string) {
  const sessions = new Map(groups.map((g) => [g.market, marketDay(groups, g.market).session]));
  return (q: Returns, market: string) =>
    period === '1D' && q.session !== sessions.get(market) ? null : valueOf(q, period);
}
