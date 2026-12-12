import type { QueryClient } from '@tanstack/react-query';

import { openPair, type PairOp, type SyntheticSymbol } from '../api/synthetic.ts';
import { drawsLine } from '../chart/chartTypes.ts';
import { useChartStore } from '../store/chartStore.ts';

/** Open (or save, the first time) the pair of `a` and `b` and return it (LP7). The symbol list is
 *  refetched first: the chart drops a symbol it does not list. */
export async function openPairSymbol(
  client: QueryClient,
  a: string,
  b: string,
  op: PairOp,
): Promise<SyntheticSymbol> {
  const saved = await openPair(a, b, op);
  await client.invalidateQueries({ queryKey: ['symbols'] });
  return saved;
}

/** Chart a pair: a line by default (a pair has no true range inside a bar). */
export function chartPair(symbol: string): void {
  const chart = useChartStore.getState();
  chart.setSymbol(symbol);
  if (!drawsLine(chart.chartType)) chart.setChartType('line');
}
