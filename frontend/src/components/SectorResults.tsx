import { useState } from 'react';

import { isIntraday } from '../api/bars.ts';
import type { SectorRun, WatchlistQuery, WatchlistRun } from '../api/watchlistRuns.ts';
import styles from './BacktestPanel.module.css';
import { EquityChart } from './EquityChart.tsx';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';
import { MetricsTable } from './MetricsTable.tsx';
import { symbolName } from './symbolName.ts';

const ratio = (v: number | null | undefined) => format(v, 'ratio');

/**
 * A watchlist run by sector (E4, ADR 0069), from the same runs as the Symbols tab (nothing ran
 * twice). Each row: what the sector's allocations added to the watchlist's one portfolio, over the
 * capital (the shares and the idle cash's interest, BT1, add up to its total return), then the
 * sector's stocks alone on the full capital against buy-and-hold of its ETF. A click on a sector
 * shows its own portfolio.
 */
export function SectorResults({
  run,
  query,
  parity,
  height,
  zone,
}: {
  run: WatchlistRun;
  query: WatchlistQuery;
  parity: boolean;
  height: number;
  zone: string;
}) {
  const [picked, setPicked] = useState<string | null>(null);
  const k = parity ? 1 : 0;
  const whole = run.portfolios[k];
  if (whole === undefined) return null;
  const interest = whole.interest;
  const own = (s: SectorRun) => s.portfolios[k];
  const shown =
    run.sectors.find((s) => s.sector === picked && own(s) !== undefined) ??
    run.sectors.find((s) => own(s) !== undefined);
  const portfolio = shown === undefined ? undefined : own(shown);
  // The measured spread (A4b) is charged where a symbol's table is sampled: on how many of each.
  const asked = query.settings.spread !== 'off' && isIntraday(run.interval);
  const charged = new Set(
    run.symbols.filter((s) => s.spread !== null && s.spread !== undefined).map((s) => s.symbol),
  );
  return (
    <>
      <p className={f.note}>
        The watchlist&apos;s one portfolio made {formatFraction(whole.strategy.total_return)}: a
        sector&apos;s share is what its allocations added over the capital (its ETF&apos;s
        included), and the shares{interest !== 0 && ', with the interest on its idle cash,'} sum to
        that total. Then each sector&apos;s stocks alone on the full capital, against buy-and-hold
        of its ETF.
      </p>
      <table className={`${f.table} ${styles.wide}`} aria-label="Sectors">
        <thead>
          <tr>
            <th scope="col">Sector</th>
            <th scope="col">Symbols</th>
            <th
              scope="col"
              title="What its allocations added to the one portfolio, over the capital"
            >
              Share of the portfolio
            </th>
            <th scope="col">Allocations</th>
            <th scope="col" title="Its stocks alone on the full capital">
              Net annual
            </th>
            <th scope="col">Max drawdown</th>
            <th scope="col">Sharpe</th>
            <th
              scope="col"
              title="Buy-and-hold of its ETF (Tel Aviv: its index) over the same bars"
            >
              Benchmark
            </th>
            {asked && <th scope="col">Measured spread</th>}
          </tr>
        </thead>
        <tbody>
          {run.sectors.map((s) => {
            const part = s.attribution[k];
            const p = own(s);
            return (
              <tr key={s.sector} aria-current={s === shown}>
                <th scope="row">
                  {p === undefined ? (
                    s.sector
                  ) : (
                    <button
                      type="button"
                      className={styles.pick}
                      aria-expanded={s === shown}
                      onClick={() => {
                        setPicked(s.sector);
                      }}
                    >
                      {s.sector}
                    </button>
                  )}
                </th>
                <td title={s.symbols.map(symbolName).join(', ')}>{s.symbols.length}</td>
                <td>{formatFraction(part?.share)}</td>
                <td title={`${String(part?.skipped ?? 0)} entries not taken`}>
                  {part?.allocations ?? '—'}
                </td>
                <td>{formatFraction(p?.strategy.cagr)}</td>
                <td>{formatFraction(p?.strategy.max_drawdown)}</td>
                <td>{ratio(p?.strategy.sharpe)}</td>
                <td>
                  {p === undefined
                    ? '—'
                    : `${s.benchmark === null ? 'Its symbols' : symbolName(s.benchmark)} ${formatFraction(p.buy_and_hold.cagr)}`}
                </td>
                {asked && (
                  <td>
                    {s.symbols.filter((x) => charged.has(x)).length} of {s.symbols.length}
                  </td>
                )}
              </tr>
            );
          })}
          {interest !== 0 && (
            <tr>
              <th scope="row">Interest on idle cash</th>
              <td>—</td>
              <td>{formatFraction(interest)}</td>
              <td>—</td>
              <td colSpan={asked ? 5 : 4}>
                {format(query.settings.calc?.risk_free_pct, 'percent')} a year on the cash no
                allocation holds
              </td>
            </tr>
          )}
          <tr>
            <th scope="row">All sectors</th>
            <td>{run.sectors.reduce((n, s) => n + s.symbols.length, 0)}</td>
            <td>
              {formatFraction(
                run.sectors.reduce((x, s) => x + (s.attribution[k]?.share ?? 0), interest),
              )}
            </td>
            <td>{whole.strategy.trades}</td>
            <td colSpan={asked ? 5 : 4}>
              All the watchlist&apos;s symbols together (the All symbols together tab)
            </td>
          </tr>
        </tbody>
      </table>
      {shown !== undefined && portfolio !== undefined && (
        <>
          <EquityChart
            time={portfolio.time}
            equity={portfolio.equity}
            held={portfolio.buy_and_hold_equity}
            split={null}
            capital={query.settings.capital}
            height={height - 40}
            zone={zone}
          />
          <p className={f.note}>
            {shown.sector}: its {shown.symbols.length - (shown.benchmark === null ? 0 : 1)} symbols
            alone on the full capital, {parity ? 'in risk parity' : 'in equal weight'};{' '}
            {portfolio.strategy.trades} allocations, {portfolio.skipped} entries not taken. Against{' '}
            {shown.benchmark === null
              ? 'buy-and-hold of the same symbols in equal weight (its ETF did not run).'
              : `buy-and-hold of ${symbolName(shown.benchmark)} from the portfolio's first bar (cash until ${symbolName(shown.benchmark)}'s first bar if later).`}
          </p>
          <MetricsTable
            label={`${shown.sector} portfolio`}
            strategy={portfolio.strategy}
            held={portfolio.buy_and_hold}
          />
        </>
      )}
    </>
  );
}
