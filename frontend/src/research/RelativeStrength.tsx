import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { TREND_WINDOW, useSectorReturns, useStrength, type Basis } from '../api/sectors.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { signedPercent, yearsBack } from './format.ts';
import { LineChart } from './LineChart.tsx';
import styles from './Research.module.css';

const RANGES = [
  ['1Y', 1],
  ['3Y', 3],
  ['5Y', 5],
  ['All', null],
] as const;
type Range = (typeof RANGES)[number][0];
const WINDOWS = [21, 63, 126];
const TREND_WORD = { up: 'rising', down: 'falling', flat: 'flat' } as const;

/**
 * One symbol's relative strength against a benchmark (E2, ADR 0067): the ratio of the two on the
 * days both trade, 100 at the range's first day, and the trend of its last bars. The symbols and
 * their default references come from the backend's groups.
 */
export function RelativeStrength({
  basis,
  symbol,
  onSymbol,
}: {
  basis: Basis;
  /** The symbol picked on the Returns tab; null: the first sector's ETF. */
  symbol: string | null;
  onSymbol: (symbol: string) => void;
}) {
  const sectorsQuery = useSectorReturns(basis, TREND_WINDOW);
  const sectors = sectorsQuery.data;
  const [benchmark, setBenchmark] = useState('');
  const [range, setRange] = useState<Range>('1Y');
  const [window, setWindow] = useState(TREND_WINDOW);
  const groups = sectors?.groups ?? [];
  const market = sectors?.market ?? null;
  const picked = symbol ?? groups[0]?.benchmark?.symbol ?? '';
  const years = RANGES.find(([id]) => id === range)?.[1] ?? null;
  const asOf = market?.last ?? new Date().toISOString().slice(0, 10);
  const strength = useStrength({
    symbol: picked,
    benchmark: benchmark === picked ? '' : benchmark,
    basis,
    window,
    since: years === null ? '' : yearsBack(asOf, years),
  });
  const data = strength.data;
  const references = [market, ...groups.map((g) => g.benchmark)].filter((r) => r !== null);
  const last = data === undefined ? null : (data.rs.at(-1) ?? null);
  const fitted = data === undefined ? null : (data.trend.at(-1) ?? null);

  return (
    <>
      <div className={styles.bar}>
        <label className={styles.field}>
          Symbol
          <select
            className={styles.select}
            value={picked}
            onChange={(event) => {
              onSymbol(event.target.value);
              setBenchmark('');
            }}
          >
            {groups.map((group) => (
              <optgroup key={group.name} label={group.name}>
                {[group.benchmark, ...group.members]
                  .filter((r) => r !== null)
                  .map((r) => (
                    <option key={r.symbol} value={r.symbol}>
                      {r.display}
                    </option>
                  ))}
              </optgroup>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Against
          <select
            className={styles.select}
            value={benchmark}
            onChange={(event) => {
              setBenchmark(event.target.value);
            }}
          >
            <option value="">Its own reference</option>
            {references
              .filter((r) => r.symbol !== picked)
              .map((r) => (
                <option key={r.symbol} value={r.symbol}>
                  {r.display}
                </option>
              ))}
          </select>
        </label>
        <div className={styles.group} role="group" aria-label="Range">
          {RANGES.map(([id]) => (
            <button
              key={id}
              type="button"
              className={styles.choice}
              aria-pressed={range === id}
              onClick={() => {
                setRange(id);
              }}
            >
              {id}
            </button>
          ))}
        </div>
        <label className={styles.field}>
          Trend over
          <select
            className={styles.select}
            value={window}
            onChange={(event) => {
              setWindow(Number(event.target.value));
            }}
          >
            {WINDOWS.map((w) => (
              <option key={w} value={w}>
                {w} sessions
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className={styles.page}>
        {sectorsQuery.isError && (
          <p className={styles.error} role="alert">
            {errorText(sectorsQuery.error)}
          </p>
        )}
        {sectors === undefined && !sectorsQuery.isError && (
          <p className={styles.note} role="status">
            Loading the sectors…
          </p>
        )}
        {strength.isError && (
          <p className={styles.error} role="alert">
            {errorText(strength.error)}
          </p>
        )}
        {data !== undefined && (
          <>
            <p className={styles.note} role="status">
              {data.time.length === 0 || last === null
                ? `${data.symbol} and ${data.benchmark} share no day in this range.`
                : `${data.symbol} against ${data.benchmark} since ${data.time[0] ?? ''}: ` +
                  `${last.toFixed(1)} (${signedPercent(last / 100 - 1)}). ` +
                  (data.direction === null
                    ? `No trend yet: fewer than ${String(data.window)} sessions.`
                    : `Over the last ${String(data.window)} sessions its fitted line is ${TREND_WORD[data.direction]} (${signedPercent(fitted)}).`)}
              {data.inDollars &&
                ' Both are in US dollars: the result carries the exchange rate’s own move.'}
              {data.basis === 'price' &&
                basis === 'total' &&
                !strength.isPlaceholderData &&
                ' Price returns on both sides: an index pays no dividends.'}
            </p>
            <LineChart
              time={data.time}
              lines={[{ name: data.symbol, values: data.rs }]}
              level={100}
              label={
                data.time.length === 0 || last === null
                  ? `${data.symbol} against ${data.benchmark}: no day both have`
                  : `${data.symbol} against ${data.benchmark}, 100 on ${data.time[0] ?? ''}: ${last.toFixed(1)} on ${data.time.at(-1) ?? ''}`
              }
              readout={(i) => {
                const value = data.rs[i] ?? null;
                return (
                  `${data.time[i] ?? ''} · ${value === null ? '—' : value.toFixed(1)}` +
                  ` (${signedPercent(value === null ? null : value / 100 - 1)} since ${data.time[0] ?? ''})` +
                  ` · trend ${signedPercent(data.trend[i] ?? null)}`
                );
              }}
            />
          </>
        )}
        <p className={styles.note}>
          The ratio of the two {(data?.basis ?? basis) === 'total' ? 'total-return' : 'price'}{' '}
          series on the days both trade, 100 at the first day shown. Above 100 the symbol has gained
          on its benchmark since then; the dashed line is 100. Explained, with the formulas, in{' '}
          <LearnLink target="relative-strength">Relative strength</LearnLink>.
        </p>
      </div>
    </>
  );
}
