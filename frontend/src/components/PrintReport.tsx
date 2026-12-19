import { useEffect } from 'react';
import { createPortal } from 'react-dom';

import type { BacktestQuery, BacktestResult } from '../api/backtest.ts';
import { DrawdownPeriods } from './DrawdownPeriods.tsx';
import { EquityChart } from './EquityChart.tsx';
import { formatBarTime } from './formatClock.ts';
import { format, formatFraction } from './formatNumber.ts';
import { KpiStrip } from './KpiStrip.tsx';
import { MetricsTable } from './MetricsTable.tsx';
import { MonthlyReturns } from './MonthlyReturns.tsx';
import styles from './PrintReport.module.css';
import { RollingChart } from './RollingChart.tsx';
import { costsText } from './strategyText.ts';
import { TradeStatsTable } from './TradeStatsTable.tsx';
import { TradesTable } from './TradesTable.tsx';

/** The body's class while a report is printed: the page shows the report alone. */
const PRINTING = 'printing-report';
/** The first trades on paper. */
const TRADES = 10;
/** Time for the charts to measure the report's width before the print dialog opens (ms). */
const SETTLE = 200;

const ratio = (v: number) => format(v, 'ratio');
const nothing = () => undefined;

/**
 * A backtest's one-page report (XY3, ADR 0173), printed or saved as PDF through the browser's own
 * dialog: the run's header, its key numbers against buy-and-hold, the equity with its drawdown
 * strip, the Performance table, the five deepest drawdowns, the months, the first ten trades and
 * the rolling Sharpe and volatility (63 sessions); the months and the trades on a second page.
 * It is drawn off screen at an A4 page's width, always dark on white whatever the app's theme,
 * its charts as SVG (vectors on paper); it goes once the print dialog closes, so printing
 * anything else is as before.
 */
export function PrintReport({
  data,
  query,
  strategy,
  zone,
  onDone,
}: {
  data: BacktestResult;
  query: BacktestQuery;
  /** The strategy's name (a saved run's, or 'Unsaved'). */
  strategy: string;
  zone: string;
  onDone: () => void;
}) {
  useEffect(() => {
    document.body.classList.add(PRINTING);
    window.addEventListener('afterprint', onDone, { once: true });
    const timer = window.setTimeout(() => {
      window.print();
    }, SETTLE);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('afterprint', onDone);
      document.body.classList.remove(PRINTING);
    };
  }, [onDone]);

  const window63 = data.rolling?.windows.find((w) => w.window === 63);
  const enough = window63 !== undefined && (data.rolling?.days.length ?? 0) >= 63;
  const first = data.time[0];
  const last = data.time.at(-1);

  return createPortal(
    <article className={styles.report} data-theme="light" aria-label="Backtest report">
      {/* A4 portrait only while the report is up: printing anything else is as before. */}
      <style>{'@page { size: A4 portrait; margin: 12mm; }'}</style>
      <header className={styles.head}>
        <h1>
          {strategy} · {data.symbol} · {data.interval}
        </h1>
        <p>
          {first === undefined || last === undefined
            ? ''
            : `${formatBarTime(first, zone)} to ${formatBarTime(last, zone)}`}{' '}
          · {format(data.bars, 'count')} bars · capital {format(query.settings.capital, 'money')} ·{' '}
          {costsText(query.settings)} · profile {query.strategy.profile}
        </p>
      </header>
      <KpiStrip strategy={data.strategy} held={data.buyAndHold} />
      <EquityChart
        time={data.time}
        equity={data.equity}
        held={data.buyAndHoldEquity}
        split={null}
        capital={query.settings.capital}
        height={240}
        zone={zone}
        periods={data.drawdowns.strategy}
        controls={false}
      />
      <div className={styles.columns}>
        <MetricsTable label="Performance" strategy={data.strategy} held={data.buyAndHold} />
        <TradeStatsTable sides={data.sides} />
      </div>
      <section className={styles.block}>
        <h2>Deepest drawdowns</h2>
        <DrawdownPeriods label="Strategy" periods={data.drawdowns.strategy} zone={zone} />
      </section>
      {data.rolling !== null && enough && (
        <div className={`${styles.columns} ${styles.block}`}>
          <RollingChart
            title="Rolling Sharpe (63 sessions)"
            days={data.rolling.days}
            lines={[
              { label: 'Strategy', values: window63.sharpe, look: 'strategy' },
              { label: 'Buy & hold', values: window63.buy_and_hold_sharpe, look: 'held' },
            ]}
            reference={0}
            tick={ratio}
            controls={false}
          />
          <RollingChart
            title="Rolling volatility (63 sessions)"
            days={data.rolling.days}
            lines={[
              { label: 'Strategy', values: window63.volatility, look: 'strategy' },
              { label: 'Buy & hold', values: window63.buy_and_hold_volatility, look: 'held' },
            ]}
            reference={null}
            tick={formatFraction}
            controls={false}
          />
        </div>
      )}
      <section className={`${styles.block} ${styles.page}`}>
        <h2>Monthly returns</h2>
        <MonthlyReturns months={data.months} />
      </section>
      <section className={styles.block}>
        <h2>
          {data.trades.length > TRADES
            ? `The first ${String(TRADES)} of ${format(data.trades.length, 'count')} trades`
            : 'Trades'}
        </h2>
        <TradesTable trades={data.trades.slice(0, TRADES)} zone={zone} onPick={nothing} />
      </section>
      <footer className={styles.foot}>
        ChartLab · a backtest, net of costs; not financial advice.
      </footer>
    </article>,
    document.body,
  );
}
