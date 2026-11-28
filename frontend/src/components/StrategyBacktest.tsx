import { useBacktest } from '../api/backtest.ts';
import type { Strategy } from '../api/strategies.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import f from './ForecastPanel.module.css';
import { formatFraction, formatPrice } from './formatNumber.ts';
import { MetricsTable } from './MetricsTable.tsx';
import { NumberField } from './NumberField.tsx';
import styles from './StrategyPanel.module.css';
import { StrategyResearch } from './StrategyResearch.tsx';
import { useChartSignals } from './useChartSignals.ts';

const pct = formatFraction;

/**
 * Run the strategy on the chart's symbol (P4 B1): the strategy against buy-and-hold over the same
 * bars, net of costs, and the hindsight ceiling. B2 adds the equity curve and the trades.
 */
export function StrategyBacktest({ strategy }: { strategy: Strategy }) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const { profile, onDecision } = useChartSignals();
  const range = useStrategyStore((s) => s.current?.range) ?? { start: null, until: null };
  const { setRange } = useStrategyStore.getState();
  const settings = useStrategyStore((s) => s.settings);
  const { setSettings } = useStrategyStore.getState();
  const query = useStrategyStore((s) => s.run?.query ?? null);
  const resultsOpen = useStrategyStore((s) => s.resultsOpen);
  const showTrades = useStrategyStore((s) => s.showTrades);
  const { showRun, setResultsOpen, setShowTrades } = useStrategyStore.getState();
  const result = useBacktest(query);
  // A result shown belongs to the strategy and the symbol on screen.
  const shown = query !== null && query.strategy === strategy && query.symbol === symbol;
  const data = shown ? result.data : undefined;
  const d = data?.decisions;

  return (
    <div className={f.section}>
      <h3 className={f.heading}>Backtest</h3>
      <div className={styles.actions}>
        <NumberField
          label="Capital"
          value={settings.capital}
          min={0}
          max={1e12}
          step={1000}
          onCommit={(capital) => {
            setSettings({ ...settings, capital });
          }}
        />
        <NumberField
          label="Cost % a fill"
          value={settings.cost_pct}
          min={-1e-9}
          max={5}
          step={0.01}
          onCommit={(cost_pct) => {
            setSettings({ ...settings, cost_pct });
          }}
        />
        {(['start', 'until'] as const).map((key) => (
          <label key={key} className={f.field}>
            {key === 'start' ? 'From' : 'To'}
            <input
              type="date"
              className={f.input}
              value={range[key] ?? ''}
              onChange={(event) => {
                setRange({ ...range, [key]: event.target.value || null });
              }}
            />
          </label>
        ))}
        <button
          type="button"
          className={f.button}
          onClick={() => {
            const next = {
              symbol,
              interval: onDecision ? interval : null,
              strategy,
              settings,
              ...range,
            };
            showRun({ query: next, split: null });
          }}
        >
          Run backtest
        </button>
      </div>
      {shown && result.isFetching && (
        <p className={f.note} role="status">
          Running the backtest…
        </p>
      )}
      {shown && result.isError && (
        <p className={styles.error} role="alert">
          {result.error.message}
        </p>
      )}
      {data !== undefined && d !== undefined && (
        <>
          <MetricsTable label="Backtest results" strategy={data.strategy} held={data.buyAndHold} />
          <p className={f.note}>
            Hindsight ceiling (reversals and conflicts decided with the future: not achievable): net
            annual return {pct(data.hindsight.cagr)}, net profit{' '}
            {formatPrice(data.hindsight.netProfit, 0)}.
          </p>
          <p className={f.note}>
            {d.opposite} opposite entries in a position (reversed {d.reversed}, closed {d.closed},
            held {d.held}); {d.conflicts} bars with both entries (long {d.conflict_long}, short{' '}
            {d.conflict_short}, neither {d.conflict_none}); {d.skipped_by_cap} entries over the cap
            of {data.maxTrades} a {profile?.capPeriod ?? 'period'}.
          </p>
          {Object.keys(d.scores).length > 0 && (
            <p className={f.note}>
              After an opposite entry, over {data.reversalWindow} bars, a year: reverse{' '}
              {pct(d.scores['reverse'] ?? null)}, close {pct(d.scores['close'] ?? null)}, hold{' '}
              {pct(d.scores['hold'] ?? null)}.
            </p>
          )}
          <p className={f.note}>
            Over {data.bars} {data.interval} bars, {query?.settings.cost_pct}% a fill, the whole
            equity in each trade
            {data.openAtEnd ? '; the trade still open is closed at the last close' : ''}.
          </p>
          <div className={styles.actions}>
            {!resultsOpen && (
              <button
                type="button"
                className={f.button}
                onClick={() => {
                  setResultsOpen(true);
                }}
              >
                Open the results
              </button>
            )}
            <button
              type="button"
              className={f.button}
              aria-pressed={showTrades}
              onClick={() => {
                setShowTrades(!showTrades);
              }}
            >
              {showTrades ? 'Hide trades on the chart' : 'Show trades on the chart'}
            </button>
          </div>
          {/* A new backtest starts a new research (keyed: none of the last one's state stays). */}
          {query !== null && <StrategyResearch key={JSON.stringify(query)} query={query} />}
        </>
      )}
    </div>
  );
}
