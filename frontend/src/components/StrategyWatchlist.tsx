import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { postedKey } from '../api/evaluate.ts';
import type { Strategy } from '../api/strategies.ts';
import { activeWatchlist, useShownWatchlists } from '../api/watchlists.ts';
import { withCalc } from '../api/calc.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import f from './ForecastPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './StrategyPanel.module.css';
import { useChartSignals } from './useChartSignals.ts';
import { Button } from './Button.tsx';

/**
 * The Watchlist section (P4 B5, ADR 0048): the strategy in the tab on every symbol of the watchlist
 * open in the app, at the backtest's dates and costs, and its portfolio on one capital (equal
 * weight, or risk parity at a target volatility); and the screener on each symbol's last closed
 * bar. The results open under the chart; each symbol's run counts among its trials.
 */
export function StrategyWatchlist({ strategy }: { strategy: Strategy }) {
  const watchlist = activeWatchlist(
    useShownWatchlists() ?? [],
    useWatchlistStore((s) => s.active),
  );
  const interval = useChartStore((s) => s.interval);
  const { onDecision } = useChartSignals();
  const range = useStrategyStore((s) => s.current?.range) ?? { start: null, until: null };
  const settings = useStrategyStore((s) => s.settings);
  const { showWatchlistRun, showScreen } = useStrategyStore.getState();
  const [target, setTarget] = useState(10);
  const [forecast, setForecast] = useState(false);
  const symbols = [...new Set(watchlist?.sections.flatMap((s) => s.symbols) ?? [])];
  const decided = onDecision ? interval : null;
  const client = useQueryClient();
  /** Each click runs again (bars may have closed or been refreshed since). */
  const fresh = (path: string, query: object) =>
    void client.resetQueries({ queryKey: postedKey(path, query), exact: true });

  return (
    <section className={f.section} aria-labelledby="strategy-watchlist">
      <h3 id="strategy-watchlist" className={f.heading}>
        Across the watchlist
      </h3>
      <p className={f.note}>
        {watchlist === undefined
          ? 'No watchlist open.'
          : `${watchlist.name}: ${String(symbols.length)} symbols. The bars come from the cache; only the stale ones are refreshed.`}
      </p>
      <div className={styles.actions}>
        <NumberField
          label="Risk parity: volatility % a year"
          text="Risk parity: volatility, a year"
          unit="%"
          value={target}
          above={0}
          max={100}
          step={1}
          onCommit={setTarget}
        />
        <Button
          size="sm"
          disabled={symbols.length === 0}
          onClick={() => {
            const query = {
              symbols,
              strategy,
              interval: decided,
              settings: withCalc(settings),
              ...range,
              target_volatility_pct: target,
            };
            fresh('/watchlist/run', query);
            showWatchlistRun(query);
          }}
        >
          Run on watchlist
        </Button>
      </div>
      <div className={styles.actions}>
        <label className={f.check}>
          <input
            type="checkbox"
            checked={forecast}
            onChange={(event) => {
              setForecast(event.target.checked);
            }}
          />
          With the forecast&apos;s P(up) (seconds a symbol)
        </label>
        <Button
          size="sm"
          disabled={symbols.length === 0}
          onClick={() => {
            const query = { symbols, strategy, interval: decided, forecast };
            fresh('/watchlist/screen', query);
            showScreen(query);
          }}
        >
          Screen
        </Button>
      </div>
    </section>
  );
}
