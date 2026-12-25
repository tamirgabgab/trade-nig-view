import { marketDay, valueOf, type MarketGroup, type StockRow } from '../api/markets.ts';

export const MOVER_LISTS = ['up', 'down', 'volume'] as const;
export type MoverList = (typeof MOVER_LISTS)[number];

/**
 * A market's stocks by their move, the largest first (G5-7): Up and Down by the period's change
 * ('1D': the day's), those that moved that way alone; Volume by the last bar's volume against the
 * 20 sessions before it. Only the stocks of the market's newest session count (`marketDay`).
 */
export function moverRows(
  groups: readonly MarketGroup[],
  market: string,
  list: MoverList,
  period: string,
): [StockRow, number][] {
  const { today, current } = marketDay(groups, market);
  if (list === 'volume') {
    return current
      .flatMap((r): [StockRow, number][] => (r.volumeRatio === null ? [] : [[r, r.volumeRatio]]))
      .sort((a, b) => b[1] - a[1]);
  }
  const sign = list === 'up' ? 1 : -1;
  return (period === '1D' ? today : current)
    .flatMap((r): [StockRow, number][] => {
      const v = valueOf(r, period);
      return v === null || v * sign <= 0 ? [] : [[r, v]];
    })
    .sort((a, b) => (b[1] - a[1]) * sign);
}
