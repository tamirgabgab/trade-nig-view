import { useCallback, useRef, useState } from 'react';

import { useBacktest, type BacktestTrade } from '../api/backtest.ts';
import { useSymbols } from '../api/market.ts';
import { useRunResult, useSavedRuns } from '../api/savedRuns.ts';
import { useProfiles } from '../api/strategies.ts';
import { isInterval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useStrategyStore, type Evaluation, type ResultsTab } from '../store/strategyStore.ts';
import { BacktestNotes } from './BacktestNotes.tsx';
import styles from './BacktestPanel.module.css';
import { CompareRuns } from './CompareRuns.tsx';
import { Button } from './Button.tsx';
import { CsvButton } from './CsvButton.tsx';
import { csvFileName } from './csv.ts';
import { backtestDrawdowns, backtestEquity, backtestTrades } from './csvTables.ts';
import { DayCalendar } from './DayCalendar.tsx';
import { EquityChart } from './EquityChart.tsx';
import f from './ForecastPanel.module.css';
import { KpiStrip } from './KpiStrip.tsx';
import { useDebounced } from './lab/useDebounced.ts';
import { useChangedRun, useRunForm } from './backtestForm.ts';
import { StaleLine } from './StaleLine.tsx';
import old from './StaleLine.module.css';
import { useBoxHeight } from './useBoxHeight.ts';
import { LuckResults } from './LuckResults.tsx';
import { MetricsTable } from './MetricsTable.tsx';
import { MonthlyReturns } from './MonthlyReturns.tsx';
import { EquityFactors } from './EquityFactors.tsx';
import { PracticeResults } from './PracticeResults.tsx';
import { PrintReport } from './PrintReport.tsx';
import { ResizeHandle } from './ResizeHandle.tsx';
import { RiskOverTime } from './RiskOverTime.tsx';
import { ScreenerResults } from './ScreenerResults.tsx';
import { SweepResults } from './SweepResults.tsx';
import { TradeStatsTable } from './TradeStatsTable.tsx';
import { TradesTable } from './TradesTable.tsx';
import { tabPanel } from './tabPanel.ts';
import { Tabs } from './Tabs.tsx';
import { costsText } from './strategyText.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { WalkResults } from './WalkResults.tsx';
import { WatchlistResults } from './WatchlistResults.tsx';
import { datesIn } from './calendar.ts';
import { symbolName } from './symbolName.ts';

const RUN_TABS: [ResultsTab, string][] = [
  ['overview', 'Overview'],
  ['performance', 'Performance'],
  ['trades', 'Trades'],
  ['monthly', 'Calendar'],
  ['risk', 'Risk over time'],
];
/** The run's tabs with a CSV file, and its name (LP10; XY1's drawdown periods). */
const CSV_OF: Partial<Record<ResultsTab, 'trades' | 'equity' | 'drawdowns'>> = {
  overview: 'equity',
  trades: 'trades',
  risk: 'drawdowns',
};
const CSV_TABLES = {
  trades: backtestTrades,
  equity: backtestEquity,
  drawdowns: backtestDrawdowns,
};
const EVALUATION_TABS: [Evaluation, string][] = [
  ['sweep', 'Sweep'],
  ['walk', 'Walk-forward'],
  ['luck', 'Luck'],
  ['symbols', 'Symbols'],
  ['portfolio', 'All symbols together'],
  ['sectors', 'Sectors'],
  ['screener', 'Screener'],
];
/** The panel's header, the chart's readout and the padding: the equity chart gets the rest. */
const CHROME = 76;
/** The line over results of an earlier form (UI1). */
const STALE_ROOM = 36;
/** The KPI strip's height on one line, until it is measured (G3). */
const KPI_ROOM = 68;
/** Room the chart above keeps, whatever height was saved (on a taller window). */
const CHART_ROOM = 200;

/**
 * The results of the last backtest under the chart (P4 B2), like a strategy tester: the equity
 * against buy-and-hold with the drawdowns, the metrics and the trades by side, every trade (one
 * scrolls the chart to it) and the calendar of returns (G3: under the five key numbers); then the Evaluate section's last sweep,
 * walk-forward and luck check (B4), and the Watchlist section's run, portfolio and screen (B5). It
 * opens after each; its height is remembered.
 */
export function BacktestPanel({ className }: { className?: string | undefined }) {
  const run = useStrategyStore((s) => s.run);
  // The strategy's name in a file's name, while the run is of the strategy open (as saved).
  const strategy = useStrategyStore((s) => s.current);
  const open = useStrategyStore((s) => s.resultsOpen);
  const chosen = useStrategyStore((s) => s.resultsTab);
  const sweep = useStrategyStore((s) => s.sweep);
  const walk = useStrategyStore((s) => s.walk);
  const luck = useStrategyStore((s) => s.luck);
  const watchlistRun = useStrategyStore((s) => s.watchlistRun);
  const screen = useStrategyStore((s) => s.screen);
  const compare = useStrategyStore((s) => s.compare);
  const { setResultsOpen: setOpen, setResultsTab: setTab } = useStrategyStore.getState();
  const saved = usePanelWidthStore((s) => s.results);
  const height = Math.max(
    Math.min(saved, window.innerHeight - CHART_ROOM),
    CHROME + KPI_ROOM + 120,
  );
  // The strip wraps on a narrow panel or a larger text: the chart gets what it leaves.
  const [kpiRef, kpiHeight] = useBoxHeight(KPI_ROOM);
  const full = useRunResult(run);
  // A saved run's name as listed now (kept and named since it was opened, too).
  const savedRow = useSavedRuns().data?.find((r) => r.id === run?.saved);
  const [printing, setPrinting] = useState(false);
  const stopPrinting = useCallback(() => {
    setPrinting(false);
  }, []);
  // A replay of the run's symbol and bars (B6): only what is known at its bar.
  const replay = useReplayStore();
  const chartInterval = useChartStore((s) => s.interval);
  // A saved run stays as it was saved: a replay does not run it again on today's bars.
  const replaying =
    run?.saved === undefined &&
    replay.mode === 'on' &&
    full.data !== undefined &&
    replay.symbol === full.data.symbol &&
    chartInterval === full.data.interval;
  const cursor = useDebounced(replaying ? replay.cursor : null, 250);
  const cut = useBacktest(cursor !== null && run !== null ? { ...run.query, cursor } : null, true);
  const result = cursor !== null ? cut : full;
  const practising = usePracticeStore((s) => s.session !== null);
  const practiceShown = usePracticeStore((s) => s.shown !== null);
  const practiceSymbol = usePracticeStore((s) => s.session?.symbol ?? s.shown?.symbol);
  const tabSettings = useStrategyStore((s) => s.settings);
  const practiceSettings = usePracticeStore((s) => s.shown?.settings) ?? tabSettings;
  const zone = useDisplayTimeZone();
  const profiles = useProfiles().data ?? [];
  const symbols = useSymbols().data ?? [];
  const asked = {
    sweep,
    walk,
    luck,
    symbols: watchlistRun,
    portfolio: watchlistRun,
    sectors: watchlistRun,
    screener: screen,
  };
  // While practising, only the practice: the strategy's runs stay hidden until it ends.
  const practice: [ResultsTab, string][] =
    practising || practiceShown ? [['practice', 'Practice']] : [];
  const tabs = practising
    ? practice
    : [
        ...(run === null ? [] : RUN_TABS),
        ...EVALUATION_TABS.filter(([id]) => asked[id] !== null),
        ...(compare === null ? [] : ([['compare', 'Compare']] as [ResultsTab, string][])),
        ...practice,
      ];
  const tab = tabs.some(([id]) => id === chosen) ? chosen : tabs[0]?.[0];
  const changed = useChangedRun(run);
  const runForm = useRunForm();
  const body = useRef<HTMLDivElement>(null);
  if (!open || tab === undefined) return null;
  const data = result.data;
  const evaluated = tab === 'sweep' ? sweep : tab === 'walk' ? walk : tab === 'luck' ? luck : null;
  const onRun = RUN_TABS.some(([id]) => id === tab);
  const stale = onRun && changed !== null;
  const csvOf = CSV_OF[tab];
  const onWatchlist = tab === 'symbols' || tab === 'portfolio' || tab === 'sectors';
  const listed = tab === 'screener' ? screen : onWatchlist ? watchlistRun : null;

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
        <Tabs
          id="results"
          label="Results"
          tabs={tabs}
          value={tab}
          className={styles.tabs}
          onChange={setTab}
        />
        <span className={styles.title}>
          {tab === 'compare'
            ? 'Two saved runs: A and B'
            : tab === 'practice'
              ? `${symbolName(practiceSymbol ?? '')} · ${costsText(practiceSettings)} · your orders fill at the next open`
              : listed !== null
                ? `${String(listed.symbols.length)} symbols${'settings' in listed ? ` · ${costsText(listed.settings)}` : ' · the last closed bar'}`
                : evaluated !== null
                  ? `${symbolName(evaluated.symbol)} · ${costsText(evaluated.settings)}`
                  : run === null || data === undefined
                    ? symbolName(run?.query.symbol ?? '')
                    : `${run.saved === undefined ? '' : 'Saved run · '}${symbolName(data.symbol)} · ${data.interval} · ${String(data.bars)} bars · ${costsText(run.query.settings)}${run.split === null ? '' : ` · out of sample from ${datesIn(run.split)}`}${cursor === null ? '' : ' · to the replay’s bar'}`}
        </span>
        {onRun && run !== null && data !== undefined && csvOf !== undefined && (
          <CsvButton
            size="sm"
            name={csvOf}
            table={() => {
              const zone = symbols.find((s) => s.symbol === data.symbol)?.timezone ?? null;
              return CSV_TABLES[csvOf](data, zone);
            }}
            file={() =>
              csvFileName([
                data.symbol,
                data.interval,
                csvOf,
                strategy?.strategy === run.query.strategy ? strategy.name : null,
              ])
            }
          />
        )}
        {onRun && run !== null && data !== undefined && (
          <Button
            size="sm"
            title="One page to print or save as PDF (the browser's dialog)"
            onClick={() => {
              setPrinting(true);
            }}
          >
            Print report
          </Button>
        )}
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
      {printing && onRun && run !== null && data !== undefined && (
        <PrintReport
          data={data}
          query={run.query}
          strategy={
            savedRow !== undefined
              ? (savedRow.name ?? savedRow.summary.strategy)
              : strategy?.strategy === run.query.strategy
                ? strategy.name
                : 'Unsaved strategy'
          }
          zone={zone}
          onDone={stopPrinting}
        />
      )}
      {stale && (
        <StaleLine
          className={styles.stale}
          text="The strategy, its costs or its dates changed since this run."
          results={body}
          onAgain={() => {
            runForm(changed);
          }}
        />
      )}
      <div
        ref={body}
        className={`${styles.body} ${old.results}`}
        tabIndex={-1}
        data-stale={stale ? '' : undefined}
        {...tabPanel('results', tab)}
      >
        {tab === 'sweep' && sweep !== null && <SweepResults query={sweep} />}
        {tab === 'walk' && walk !== null && (
          <WalkResults query={walk} height={height - CHROME} zone={zone} />
        )}
        {tab === 'luck' && luck !== null && <LuckResults query={luck} />}
        {onWatchlist && watchlistRun !== null && (
          <WatchlistResults query={watchlistRun} view={tab} height={height - CHROME} zone={zone} />
        )}
        {tab === 'screener' && screen !== null && <ScreenerResults query={screen} zone={zone} />}
        {tab === 'compare' && compare !== null && (
          <CompareRuns pair={compare} height={height - CHROME} />
        )}
        {tab === 'practice' && <PracticeResults height={height - CHROME} zone={zone} />}
        {onRun && result.isFetching && data === undefined && (
          <p className={f.note} role="status">
            Running the backtest…
          </p>
        )}
        {onRun && result.isError && cursor === null && (
          <p className={styles.error} role="alert">
            {errorText(result.error)}
          </p>
        )}
        {onRun && result.isError && cursor !== null && (
          <p className={f.note} role="status">
            Nothing traded yet at the replay&apos;s bar: {errorText(result.error)}
          </p>
        )}
        {onRun && run !== null && data !== undefined && (
          <KpiStrip ref={kpiRef} strategy={data.strategy} held={data.buyAndHold} />
        )}
        {onRun &&
          run !== null &&
          data !== undefined &&
          (tab === 'overview' ? (
            <EquityChart
              time={data.time}
              equity={data.equity}
              held={data.buyAndHoldEquity}
              split={run.split}
              capital={run.query.settings.capital}
              height={height - CHROME - kpiHeight - (stale ? STALE_ROOM : 0)}
              zone={zone}
              periods={data.drawdowns.strategy}
            />
          ) : tab === 'performance' ? (
            <>
              <div className={styles.columns}>
                <MetricsTable label="Performance" strategy={data.strategy} held={data.buyAndHold} />
                <TradeStatsTable sides={data.sides} />
              </div>
              <BacktestNotes
                data={data}
                query={run.query}
                capPeriod={profiles.find((p) => p.id === run.query.strategy.profile)?.capPeriod}
                crypto={symbols.find((s) => s.symbol === data.symbol)?.type === 'crypto'}
              />
            </>
          ) : tab === 'trades' ? (
            <TradesTable trades={data.trades} zone={zone} onPick={pick} />
          ) : tab === 'risk' ? (
            <RiskOverTime data={data} zone={zone} />
          ) : (
            <>
              <MonthlyReturns months={data.months} />
              {/* Days by session: not for weekly or monthly bars (their "days" are period ends). */}
              {data.interval !== '1W' && data.interval !== '1M' && (
                <DayCalendar
                  days={data.days}
                  equity={data.equity}
                  held={data.buyAndHoldEquity}
                  capital={run.query.settings.capital}
                />
              )}
              <EquityFactors days={data.days} equity={data.equity} />
            </>
          ))}
      </div>
    </section>
  );
}
