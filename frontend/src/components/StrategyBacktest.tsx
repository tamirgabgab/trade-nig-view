import { useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import {
  backtestKey,
  CRYPTO_COST_PCT,
  DEFAULT_COSTS,
  retryFailed,
  useBacktest,
  type CostSettings,
} from '../api/backtest.ts';
import { isIntraday, type Interval } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { useTradingDays } from '../api/tradingDays.ts';
import type { Strategy } from '../api/strategies.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { DateField } from './DateField.tsx';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';
import { MetricsTable } from './MetricsTable.tsx';
import { useChartCurrency } from './useChartCurrency.ts';
import { NumberField } from './NumberField.tsx';
import styles from './StrategyPanel.module.css';
import { StrategyResearch } from './StrategyResearch.tsx';
import { barsText, costsText, sizingText, spreadText } from './strategyText.ts';
import { useChartSignals } from './useChartSignals.ts';
import { Button } from './Button.tsx';
import { heldBy } from './useHeldSubmit.ts';

const pct = formatFraction;

/** Each fill's costs (B3), the first two shown, the rest under "More costs". */
const COSTS: {
  key: Exclude<keyof CostSettings, 'capital' | 'spread' | 'auction_fills'>;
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
  const client = useQueryClient();
  // One commission field: until a number is typed, it is the default of the chart's symbol
  // (crypto pays more a fill than a stock), so a stock after a crypto symbol goes back to its own.
  const crypto = useSymbols().data?.find((s) => s.symbol === symbol)?.type === 'crypto';
  const currency = useChartCurrency();
  useEffect(() => {
    const s = useStrategyStore.getState();
    const cost = crypto ? CRYPTO_COST_PCT : DEFAULT_COSTS.cost_pct;
    if (!s.costTyped && s.settings.cost_pct !== cost) {
      s.setSettings({ ...s.settings, cost_pct: cost });
    }
  }, [crypto]);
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
              settings,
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
            {format(data.hindsight.netProfit, 'money', { signed: true })}.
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
            Over {data.bars} {data.interval} bars
            {barsText(data.time, data.source, crypto ? 'crypto' : undefined)},{' '}
            {query === null ? '' : costsText(query.settings)}, each trade with{' '}
            {sizingText(query?.strategy.sizing)}
            {data.openAtEnd ? '; the open trade closed at the last close' : ''}
            {d.unsized > 0
              ? `; ${String(d.unsized)} entries unsized (no stop level, forecast or VaR history yet, or under one share)`
              : ''}
            {d.expired + d.cancelled > 0
              ? `; ${String(d.expired)} entry orders expired unfilled, ${String(d.cancelled)} cancelled`
              : ''}
            .{' '}
            {query !== null &&
              spreadText(
                query.settings.spread,
                data.spread,
                data.symbol,
                isIntraday(data.interval as Interval),
              )}
          </p>
          {data.auctionNote !== null && (
            <p className={f.note} role="status">
              Auction fills: {data.auctionNote}.
            </p>
          )}
          {data.haltNote !== null && (
            <p className={f.note} role="status">
              Trading halts: {data.haltNote}.
            </p>
          )}
          {data.volatilityNote !== null && (
            <p className={f.note} role="status">
              No HAR-RV forecast to size by: {data.volatilityNote}. No entry opened; no other
              forecast was used in its place.
            </p>
          )}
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
