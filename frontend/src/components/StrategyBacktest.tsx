import { useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { backtestKey, DEFAULT_COSTS, retryFailed, type CostSettings } from '../api/backtest.ts';
import { useSymbols } from '../api/market.ts';
import { useRunResult } from '../api/savedRuns.ts';
import { useTradingDays } from '../api/tradingDays.ts';
import type { Strategy } from '../api/strategies.ts';
import { withCalc } from '../api/calc.ts';
import { useChartStore } from '../store/chartStore.ts';
import { BACKTESTS_DEFAULTS, formCosts } from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { DateField } from './DateField.tsx';
import f from './ForecastPanel.module.css';
import { useChartCurrency } from './useChartCurrency.ts';
import { NumberField } from './NumberField.tsx';
import { S_SCORE_BORROW_PCT, shortsOnSScore } from './sScoreShort.ts';
import styles from './StrategyPanel.module.css';
import { StrategyResearch } from './StrategyResearch.tsx';
import { useChartSignals } from './useChartSignals.ts';
import { Button } from './Button.tsx';
import { heldBy } from './useHeldSubmit.ts';

/** Each fill's costs (B3), the first two shown, the rest under "More costs". */
const COSTS: {
  key: Exclude<keyof CostSettings, 'capital' | 'spread' | 'auction_fills' | 'calc'>;
  /** The accessible name; `text` the visible label, the unit inside the field (UX2). */
  label: string;
  text: string;
  /** A sign, or null for the symbol's currency. */
  unit: string | null;
  max: number;
  step: number;
}[] = [
  {
    key: 'cost_pct',
    label: 'Commission % a fill',
    text: 'Commission, a fill',
    unit: '%',
    max: 5,
    step: 0.01,
  },
  {
    key: 'slippage_bps',
    label: 'Slippage, bps',
    text: 'Slippage',
    unit: 'bps',
    max: 1000,
    step: 1,
  },
  {
    key: 'per_unit',
    label: 'Commission a unit',
    text: 'Commission a unit',
    unit: null,
    max: 1000,
    step: 0.005,
  },
  {
    key: 'per_fill',
    label: 'Commission a fill',
    text: 'Commission a fill',
    unit: null,
    max: 1e6,
    step: 1,
  },
  {
    key: 'slippage_range_pct',
    label: "Slippage, % of the bar before's range",
    text: "Slippage, of the bar before's range",
    unit: '%',
    max: 100,
    step: 1,
  },
  {
    key: 'borrow_pct',
    label: 'Short borrow % a year',
    text: 'Short borrow, a year',
    unit: '%',
    max: 100,
    step: 0.5,
  },
];

/**
 * Run the strategy on the chart's symbol (P4 B1): the strategy against buy-and-hold over the same
 * bars, net of costs, and the hindsight ceiling. B2 adds the equity curve and the trades.
 */
export function StrategyBacktest({ strategy }: { strategy: Strategy }) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  // The calendar offers the symbol's days with bars.
  const days = useTradingDays(symbol);
  const { onDecision } = useChartSignals();
  const range = useStrategyStore((s) => s.current?.range) ?? { start: null, until: null };
  const { setRange } = useStrategyStore.getState();
  const settings = useStrategyStore((s) => s.settings);
  const { setSettings } = useStrategyStore.getState();
  const run = useStrategyStore((s) => s.run);
  const query = run?.query ?? null;
  const resultsOpen = useStrategyStore((s) => s.resultsOpen);
  const showTrades = useStrategyStore((s) => s.showTrades);
  const { showRun, setResultsOpen, setShowTrades } = useStrategyStore.getState();
  const result = useRunResult(run);
  const client = useQueryClient();
  // One commission field: until a number is typed, it is the default of the chart's symbol
  // (crypto pays more a fill than a stock), so a stock after a crypto symbol goes back to its own.
  const symbols = useSymbols();
  const crypto = symbols.data?.find((s) => s.symbol === symbol)?.type === 'crypto';
  const loading = symbols.isPending;
  const currency = useChartCurrency();
  const backtests = useSettingsStore((s) => s.backtests);
  const setAll = useSettingsStore((s) => s.set);
  const showToast = useUiStore((s) => s.showToast);
  const followed = useStrategyStore((s) => !s.settingsTyped);
  useEffect(() => {
    const s = useStrategyStore.getState();
    // A form typed elsewhere still follows a coin or a stock, but not a later change in Settings,
    // also across a remount or a reload (the kind is kept with the form).
    if (loading || s.costTyped || (s.settingsTyped && s.costCoin === crypto)) return;
    const cost = crypto ? backtests.crypto_cost_pct : backtests.cost_pct;
    if (s.settings.cost_pct !== cost || s.costCoin !== crypto) {
      useStrategyStore.setState({ settings: { ...s.settings, cost_pct: cost }, costCoin: crypto });
    }
  }, [loading, crypto, backtests, followed]);
  // A short on the s-score pays 1% a year to borrow until a cost is typed (QB-D16), as the
  // leaderboard charges it; any other strategy pays none by default.
  const borrow = shortsOnSScore(strategy) ? S_SCORE_BORROW_PCT : 0;
  useEffect(() => {
    const s = useStrategyStore.getState();
    if (!s.settingsTyped && s.settings.borrow_pct !== borrow) {
      useStrategyStore.setState({ settings: { ...s.settings, borrow_pct: borrow } });
    }
  }, [borrow, followed]);
  // A result shown belongs to the strategy and the symbol on screen.
  const shown = query !== null && query.strategy === strategy && query.symbol === symbol;
  const data = shown ? result.data : undefined;

  return (
    <div className={f.section}>
      <div className={styles.actions}>
        <NumberField
          label="Capital"
          kind="money"
          unit={currency}
          value={settings.capital}
          above={0}
          max={1e12}
          step={1000}
          onCommit={(capital) => {
            setSettings({ ...settings, capital });
          }}
        />
        {COSTS.slice(0, 2).map((c) => (
          <NumberField
            key={c.key}
            label={c.label}
            text={c.text}
            unit={c.unit ?? currency}
            value={settings[c.key]}
            min={0}
            max={c.max}
            step={c.step}
            onCommit={(v) => {
              setSettings({ ...settings, [c.key]: v });
              if (c.key === 'cost_pct') useStrategyStore.setState({ costTyped: true });
            }}
          />
        ))}
        {(['start', 'until'] as const).map((key) => (
          <label key={key} className={f.field}>
            {key === 'start' ? 'From' : 'To'}
            <DateField
              label={key === 'start' ? 'From' : 'To'}
              optional
              days={days}
              value={range[key] ?? ''}
              onChange={(day) => {
                setRange({ ...range, [key]: day || null });
              }}
            />
          </label>
        ))}
        <Button
          size="sm"
          onClick={(e) => {
            if (heldBy(e.currentTarget.closest('aside'))) return;
            const next = {
              symbol,
              interval: onDecision ? interval : null,
              strategy,
              settings: withCalc(settings),
              ...range,
            };
            retryFailed(client, backtestKey(next));
            showRun({ query: next, split: null });
          }}
        >
          Run backtest
        </Button>
      </div>
      <details className={styles.more}>
        <summary>More costs</summary>
        <div className={styles.actions}>
          {COSTS.slice(2).map((c) => (
            <NumberField
              key={c.key}
              label={c.label}
              text={c.text}
              unit={c.unit ?? currency}
              value={settings[c.key]}
              min={0}
              max={c.max}
              step={c.step}
              onCommit={(v) => {
                setSettings({ ...settings, [c.key]: v });
              }}
            />
          ))}
          <label
            className={f.field}
            title="On intraday bars, once the symbol's spread table is sampled (Data quality tab), each fill pays half its time of day's spread. Quoted: the bid-ask gap a market order crosses. Paid: what trades paid against the mid (lower)."
          >
            Measured spread
            <select
              value={settings.spread}
              onChange={(event) => {
                setSettings({ ...settings, spread: event.target.value as CostSettings['spread'] });
              }}
            >
              <option value="quoted">Quoted (bid-ask)</option>
              <option value="paid">Paid by trades</option>
              <option value="off">Off</option>
            </select>
          </label>
          <label
            className={f.check}
            title="A fill at a session's open or close takes the listing exchange's official auction price, with no half spread, as a market-on-open or -close order would. US stocks and ETFs from 2016, once the backfill has the days; elsewhere the bar's own price."
          >
            <input
              type="checkbox"
              checked={settings.auction_fills}
              onChange={(event) => {
                setSettings({ ...settings, auction_fills: event.target.checked });
              }}
            />
            Auction fills
          </label>
        </div>
      </details>
      <div className={styles.actions}>
        <Button
          size="sm"
          onClick={() => {
            // One source (DEF6): the form's costs become Settings › Backtests'.
            const { capital, cost_pct, per_unit, per_fill, slippage_bps, spread, auction_fills } =
              settings;
            setAll({
              backtests: {
                ...backtests,
                capital,
                [crypto ? 'crypto_cost_pct' : 'cost_pct']: cost_pct,
                per_unit,
                per_fill,
                slippage_bps,
                spread,
                auction_fills,
              },
            });
            showToast('Saved as my default; also in Settings › Backtests.');
          }}
        >
          Save as my default
        </Button>
        <Button
          size="sm"
          onClick={() => {
            const { sizing, profile } = backtests;
            setAll({ backtests: { ...BACKTESTS_DEFAULTS, sizing, profile } });
            useStrategyStore
              .getState()
              .followSettings({ ...DEFAULT_COSTS, ...formCosts(BACKTESTS_DEFAULTS, crypto) });
            showToast('Back to the app’s default.');
          }}
        >
          Reset to app default
        </Button>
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
      {data !== undefined && (
        <>
          <p className={f.note} role="status">
            Done: its numbers are in the results under the chart.
          </p>
          <div className={styles.actions}>
            {!resultsOpen && (
              <Button
                size="sm"
                onClick={() => {
                  setResultsOpen(true);
                }}
              >
                Open the results
              </Button>
            )}
            <Button
              size="sm"
              aria-pressed={showTrades}
              onClick={() => {
                setShowTrades(!showTrades);
              }}
            >
              {showTrades ? 'Hide trades on the chart' : 'Show trades on the chart'}
            </Button>
          </div>
          {/* A new backtest starts a new research (keyed: none of the last one's state stays). */}
          {query !== null && <StrategyResearch key={JSON.stringify(query)} query={query} />}
        </>
      )}
    </div>
  );
}
