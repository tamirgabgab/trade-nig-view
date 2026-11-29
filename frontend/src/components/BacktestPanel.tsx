import { useState } from 'react';

import { useBacktest, type BacktestTrade } from '../api/backtest.ts';
import { isInterval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import styles from './BacktestPanel.module.css';
import { EquityChart } from './EquityChart.tsx';
import f from './ForecastPanel.module.css';
import { MetricsTable } from './MetricsTable.tsx';
import { MonthlyReturns } from './MonthlyReturns.tsx';
import { ResizeHandle } from './ResizeHandle.tsx';
import tabStyles from './SettingsDialog.module.css';
import { TradeStatsTable } from './TradeStatsTable.tsx';
import { TradesTable } from './TradesTable.tsx';
import { costsText } from './strategyText.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

type Tab = 'overview' | 'performance' | 'trades' | 'monthly';

const TABS: [Tab, string][] = [
  ['overview', 'Overview'],
  ['performance', 'Performance'],
  ['trades', 'Trades'],
  ['monthly', 'Monthly'],
];
/** The panel's header, the chart's readout and the padding: the equity chart gets the rest. */
const CHROME = 76;
/** Room the chart above keeps, whatever height was saved (on a taller window). */
const CHART_ROOM = 200;

/**
 * The results of the last backtest under the chart (P4 B2), like a strategy tester: the equity
 * against buy-and-hold with the drawdowns, the metrics and the trades by side, every trade (one
 * scrolls the chart to it) and the monthly returns. It opens after each run; its height is
 * remembered.
 */
export function BacktestPanel({ className }: { className?: string | undefined }) {
  const run = useStrategyStore((s) => s.run);
  const open = useStrategyStore((s) => s.resultsOpen);
  const setOpen = useStrategyStore((s) => s.setResultsOpen);
  const saved = usePanelWidthStore((s) => s.results);
  const height = Math.max(Math.min(saved, window.innerHeight - CHART_ROOM), CHROME + 120);
  const result = useBacktest(run?.query ?? null);
  const zone = useDisplayTimeZone();
  const [tab, setTab] = useState<Tab>('overview');
  if (!open || run === null) return null;
  const data = result.data;

  /** The trade on the chart: the run's symbol and bars first, if the chart shows others. */
  const pick = (trade: BacktestTrade) => {
    if (data === undefined) return;
    const chart = useChartStore.getState();
    if (chart.symbol !== data.symbol) chart.setSymbol(data.symbol);
    if (chart.interval !== data.interval && isInterval(data.interval)) {
      chart.setInterval(data.interval);
    }
    const now = useChartStore.getState();
    if (now.symbol !== data.symbol || now.interval !== data.interval) return; // a replay holds it
    useChartDataStore.getState().focusBar(trade.entry_time);
  };

  return (
    <section
      className={[styles.panel, className].join(' ')}
      style={{ height }}
      aria-label="Results panel"
    >
      <ResizeHandle panel="results" edge="top" label="Resize the results panel" />
      <header className={styles.header}>
        <div className={styles.tabs} role="tablist" aria-label="Results">
          {TABS.map(([id, name]) => (
            <button
              key={id}
              type="button"
              role="tab"
              id={`results-tab-${id}`}
              aria-selected={tab === id}
              aria-controls="results-body"
              className={tabStyles.tab}
              onClick={() => {
                setTab(id);
              }}
            >
              {name}
            </button>
          ))}
        </div>
        <span className={styles.title}>
          {data === undefined
            ? run.query.symbol
            : `${data.symbol} · ${data.interval} · ${String(data.bars)} bars · ${costsText(run.query.settings)}${run.split === null ? '' : ` · out of sample from ${run.split}`}`}
        </span>
        <button
          type="button"
          className={styles.close}
          aria-label="Close the results"
          title="Close the results"
          onClick={() => {
            setOpen(false);
          }}
        >
          ×
        </button>
      </header>
      <div
        className={styles.body}
        id="results-body"
        role="tabpanel"
        aria-labelledby={`results-tab-${tab}`}
      >
        {result.isFetching && data === undefined && (
          <p className={f.note} role="status">
            Running the backtest…
          </p>
        )}
        {result.isError && (
          <p className={styles.error} role="alert">
            {errorText(result.error)}
          </p>
        )}
        {data !== undefined &&
          (tab === 'overview' ? (
            <EquityChart
              time={data.time}
              equity={data.equity}
              held={data.buyAndHoldEquity}
              split={run.split}
              capital={run.query.settings.capital}
              height={height - CHROME}
              zone={zone}
            />
          ) : tab === 'performance' ? (
            <div className={styles.columns}>
              <MetricsTable label="Performance" strategy={data.strategy} held={data.buyAndHold} />
              <TradeStatsTable sides={data.sides} />
            </div>
          ) : tab === 'trades' ? (
            <TradesTable trades={data.trades} zone={zone} onPick={pick} />
          ) : (
            <MonthlyReturns months={data.months} />
          ))}
      </div>
    </section>
  );
}
