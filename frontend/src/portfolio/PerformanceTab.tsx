import { useState } from 'react';

import { useLedgerPerformance, type LedgerAccount } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import { formatFraction } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import planner from '../planner/Planner.module.css';
import { DayByDay } from './DayByDay.tsx';
import { CURRENCIES, gainMoney, money } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { Falls } from './Falls.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';

type Chart = 'value' | 'growth';
const CHART_HEIGHT = 280;
const DEFAULT_BENCHMARK = '^SP500TR';
/** Benchmarks without their dividends, said beside the returns. */
const PRICE_ONLY = new Set(['^TA125.TA', 'TA35.TA']);

/**
 * The value and returns of an account, or of every real one (XY13, ADR 0191): the daily value
 * against the money put in, or the time-weighted growth against a benchmark; each day by its
 * return (WV5); the deepest falls from a peak (DH0); each period's time- and money-weighted returns; in shekels, what the prices and the dollar's move made; and
 * each balance against the value just before it.
 */
export function PerformanceTab({
  account,
  accounts,
}: {
  account: number | null;
  accounts: readonly LedgerAccount[];
}) {
  const currency = usePortfolioScope((s) => s.currency);
  const [benchmark, setBenchmark] = useState(DEFAULT_BENCHMARK);
  const [typed, setTyped] = useState(DEFAULT_BENCHMARK);
  const [chart, setChart] = useState<Chart>('value');
  const zone = useDisplayTimeZone();
  const query = useLedgerPerformance(account, currency, benchmark);
  const data = query.data;
  const named = new Map(accounts.map((a) => [a.id, a.name]));
  const model = account !== null && accounts.find((a) => a.id === account)?.kind === 'model';
  const commit = () => {
    setBenchmark(typed.trim().toUpperCase());
  };
  const growth = data?.growth.map((g) => g * 100) ?? [];
  const bench = data?.benchmark_growth ?? [];
  // A benchmark listed after the start: flat at 100 until its first close.
  const benchFrom = bench.findIndex((b) => b !== null);
  const benchLine = bench.map((b) => (b ?? 1) * 100);
  const benchName =
    benchFrom > 0
      ? `${data?.benchmark ?? 'Benchmark'} (from ${data?.days[benchFrom] ?? ''})`
      : (data?.benchmark ?? 'Benchmark');

  return (
    <div aria-label="Performance">
      <div className={styles.bar}>
        <SegmentedControl
          label="Currency"
          options={CURRENCIES.map((c) => ({ value: c, label: c }))}
          value={currency}
          onChange={(next) => {
            usePortfolioScope.setState({ currency: next });
          }}
        />
        <label className={styles.field}>
          Benchmark
          <input
            value={typed}
            placeholder="^SP500TR"
            onChange={(e) => {
              setTyped(e.target.value);
            }}
            onBlur={commit}
            onKeyDown={(e) => {
              if (e.key === 'Enter') commit();
            }}
          />
        </label>
        <SegmentedControl
          label="Chart"
          options={[
            { value: 'value', label: 'Value' },
            { value: 'growth', label: 'Growth' },
          ]}
          value={chart}
          onChange={setChart}
        />
      </div>
      <p className={styles.note}>
        {account === null
          ? 'Every real account together (a Model portfolio is never in it). '
          : model
            ? 'A Model portfolio: theoretical, out of the real totals. '
            : ''}
        Prices are the closes, dividends come in as cash, and a fund moves with its basket between
        its balances. A split missing from the ledger makes the days before it wrong: Check splits
        on the Holdings tab.
        {PRICE_ONLY.has(benchmark) &&
          ` ${benchmark} is a price index: its dividends are not in it.`}
      </p>
      <Failed error={query.error} />
      {query.isLoading && <Skeleton label="Reading the performance…" />}
      <Warnings of={data?.warnings} />
      {data !== undefined && data.days.length === 0 && (
        <p className={styles.note}>No value yet: add a deposit, a trade or a balance.</p>
      )}
      {data !== undefined && data.days.length > 0 && (
        <>
          <section className={styles.section} aria-label="Value chart">
            {chart === 'value' ? (
              <EquityChart
                time={data.days}
                equity={data.value}
                held={data.invested}
                split={null}
                capital={data.invested[0] ?? 1}
                height={CHART_HEIGHT}
                zone={zone}
                label={`Value (${currency})`}
                heldLabel="Put in"
                subject="portfolio"
                drawdown={false}
              />
            ) : (
              <EquityChart
                time={data.days}
                equity={growth}
                held={benchFrom >= 0 ? benchLine : growth}
                split={null}
                capital={100}
                height={CHART_HEIGHT}
                zone={zone}
                label="Portfolio (time-weighted)"
                heldLabel={benchFrom >= 0 ? benchName : 'No benchmark'}
                subject="portfolio"
              />
            )}
          </section>
          <Falls data={data} />
          <DayByDay data={data} currency={currency} />
          <section className={styles.section} aria-label="Returns">
            <h2 className={styles.heading}>Returns</h2>
            <table className={planner.table} aria-label="Returns by period">
              <thead>
                <tr>
                  <th scope="col">Period</th>
                  <th scope="col">From</th>
                  <th scope="col" className={styles.num}>
                    Time-weighted
                  </th>
                  <th scope="col" className={styles.num}>
                    A year
                  </th>
                  <th scope="col" className={styles.num}>
                    Money-weighted (a year)
                  </th>
                  <th scope="col" className={styles.num}>
                    {data.benchmark ?? 'Benchmark'}
                  </th>
                  <th scope="col" className={styles.num}>
                    Profit
                  </th>
                  {currency === 'ILS' && (
                    <>
                      <th scope="col" className={styles.num}>
                        From the prices
                      </th>
                      <th scope="col" className={styles.num}>
                        From the dollar
                      </th>
                    </>
                  )}
                </tr>
              </thead>
              <tbody>
                {data.periods.map((p) => (
                  <tr key={p.name}>
                    <th scope="row">{p.name}</th>
                    <td>{formatDay(p.start)}</td>
                    <td className={styles.num}>
                      <Gain value={p.twr} text={formatFraction(p.twr)} />
                    </td>
                    <td className={styles.num}>
                      <Gain value={p.twr_yearly} text={formatFraction(p.twr_yearly)} />
                    </td>
                    <td className={styles.num}>
                      <Gain value={p.mwr} text={formatFraction(p.mwr)} />
                    </td>
                    <td className={styles.num}>
                      <Gain value={p.benchmark} text={formatFraction(p.benchmark)} />
                      {p.benchmark_yearly !== null &&
                        ` (${formatFraction(p.benchmark_yearly)} a year)`}
                    </td>
                    <td className={styles.num}>
                      <Gain value={p.profit} text={gainMoney(p.profit, currency)} />
                    </td>
                    {currency === 'ILS' && (
                      <>
                        <td className={styles.num}>
                          <Gain value={p.prices} text={gainMoney(p.prices, 'ILS')} />
                        </td>
                        <td className={styles.num}>
                          <Gain value={p.dollar} text={gainMoney(p.dollar, 'ILS')} />
                        </td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className={styles.note}>
              Time-weighted: what the investments made, deposits left out. Money-weighted: what your
              money made, its timing in. A period of more than a year is shown a year too.
            </p>
          </section>
          {data.anchors.length > 0 && (
            <section className={styles.section} aria-label="Balances">
              <h2 className={styles.heading}>Balances</h2>
              <table className={planner.table} aria-label="Balances against the value">
                <thead>
                  <tr>
                    <th scope="col">Account</th>
                    <th scope="col">Date</th>
                    <th scope="col" className={styles.num}>
                      Balance
                    </th>
                    <th scope="col" className={styles.num}>
                      Value before it
                    </th>
                    <th scope="col" className={styles.num}>
                      Gap
                    </th>
                    <th scope="col">Used as</th>
                  </tr>
                </thead>
                <tbody>
                  {data.anchors.map((a) => (
                    <tr key={`${String(a.account_id)}-${a.day}`}>
                      <td>{named.get(a.account_id)}</td>
                      <td>{formatDay(a.day)}</td>
                      <td className={styles.num}>{money(a.balance, a.currency)}</td>
                      <td className={styles.num}>{money(a.estimate, a.currency)}</td>
                      <td className={styles.num}>{formatFraction(a.gap)}</td>
                      <td>{a.anchored ? 'The new value' : 'A check'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </>
      )}
    </div>
  );
}
