import { useState } from 'react';

import type { Strategy } from '../api/strategies.ts';
import { activeWatchlist, useWatchlists } from '../api/watchlists.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import f from './ForecastPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './StrategyPanel.module.css';
import { useChartSignals } from './useChartSignals.ts';

/**
 * The Watchlist section (P4 B5, ADR 0048): the strategy in the tab on every symbol of the watchlist
 * open in the app, at the backtest's dates and costs, and its portfolio on one capital (equal
 * weight, or risk parity at a target volatility); and the screener on each symbol's last closed
 * bar. The results open under the chart; each symbol's run counts among its trials.
 */
export function StrategyWatchlist({ strategy }: { strategy: Strategy }) {
  const watchlist = activeWatchlist(
    useWatchlists().data ?? [],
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

  return (
    <section className={f.section} aria-label="Watchlist">
      <h3 className={f.heading}>Watchlist</h3>
      <p className={f.note}>
        {watchlist === undefined
          ? 'No watchlist open.'
          : `${watchlist.name}: ${String(symbols.length)} symbols. The bars come from the cache; only the stale ones are refreshed.`}
      </p>
      <div className={styles.actions}>
        <NumberField
          label="Risk parity: volatility % a year"
          value={target}
          min={0}
          max={100}
          step={1}
          onCommit={setTarget}
        />
        <button
          type="button"
          className={f.button}
          disabled={symbols.length === 0}
          onClick={() => {
            showWatchlistRun({
              symbols,
              strategy,
              interval: decided,
              settings,
              ...range,
              target_volatility_pct: target,
            });
          }}
        >
          Run on watchlist
        </button>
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
        <button
          type="button"
          className={f.button}
          disabled={symbols.length === 0}
          onClick={() => {
            showScreen({ symbols, strategy, interval: decided, forecast });
          }}
        >
          Screen
        </button>
      </div>
    </section>
  );
}
