import { hashKey, useQueryClient } from '@tanstack/react-query';
import { useShallow } from 'zustand/react/shallow';

import { backtestKey, retryFailed, type BacktestQuery } from '../api/backtest.ts';
import { withCalc } from '../api/calc.ts';
import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { sectionHeadingId, useStrategyStore, type Run } from '../store/strategyStore.ts';
import { useChartSignals } from './useChartSignals.ts';
import { heldBy } from './useHeldSubmit.ts';

/** What the Backtest form asks for on these bars, as it is now; null with no strategy open. */
function formQuery(symbol: string, interval: string | null): BacktestQuery | null {
  const { current, settings } = useStrategyStore.getState();
  if (current === null) return null;
  const range = current.range ?? { start: null, until: null };
  return { symbol, interval, strategy: current.strategy, settings: withCalc(settings), ...range };
}

/** Runs a backtest from the form: the one given, or the form's on the chart's bars. A field that
 *  shows a refused value holds it, and gets the focus. */
export function useRunForm(): (query?: BacktestQuery) => void {
  const client = useQueryClient();
  const { onDecision } = useChartSignals();
  return (given) => {
    const form = document.getElementById(`${sectionHeadingId('backtest')}-body`);
    if (heldBy(form?.closest('aside') ?? null)) return;
    const { symbol, interval } = useChartStore.getState();
    const query = given ?? formQuery(symbol, onDecision ? interval : null);
    if (query === null) return;
    retryFailed(client, backtestKey(query));
    useStrategyStore.getState().showRun({ query, split: null, form: true });
  };
}

/**
 * The backtest the form would run now on the bars of the run shown, once it is another than that
 * run (UI1, ADR 0255): the strategy, a cost, the capital or a date changed. Null: the same one, or
 * a run the form did not start (an idea's, a saved one). Another symbol on the chart is no change:
 * the results name theirs.
 */
export function useChangedRun(run: Run | null): BacktestQuery | null {
  const typed = useStrategyStore(
    useShallow((s) => ({
      current: s.current,
      settings: s.settings,
      cost: s.costTyped,
      coin: s.costCoin,
    })),
  );
  useSettingsStore((s) => s.calculations);
  const backtests = useSettingsStore((s) => s.backtests);
  const symbols = useSymbols().data;
  if (run?.form !== true) return null;
  const now = formQuery(run.query.symbol, run.query.interval);
  if (now === null) return null;
  // A commission not typed follows the chart, a coin's or a stock's: here, the run's symbol.
  const coin = symbols?.find((s) => s.symbol === run.query.symbol)?.type === 'crypto';
  if (symbols !== undefined && !typed.cost && typed.coin !== coin) {
    const cost = coin ? backtests.crypto_cost_pct : backtests.cost_pct;
    now.settings = { ...now.settings, cost_pct: cost };
  }
  return hashKey([now]) === hashKey([run.query]) ? null : now;
}
