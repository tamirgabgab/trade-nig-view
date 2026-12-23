import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { TREND_WINDOW, useCorrelation, type Basis } from '../api/sectors.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { GroupSelect } from './GroupSelect.tsx';
import { LineChart } from './LineChart.tsx';
import styles from './Research.module.css';
import { Survivorship } from './Survivorship.tsx';
import { diverging } from './format.ts';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { symbolName } from '../components/symbolName.ts';

const WINDOWS = [21, 63, 126, 252];

/** Correlation's colours (UX4): blue and orange, not the gain/loss green and red. */
const CORR: [string, string] = ['var(--color-corr-pos)', 'var(--color-corr-neg)'];
/**
 * The correlation of daily log returns over the last sessions (E3, ADR 0068): the sector ETFs
 * with the market, or one group's benchmark with its members. A cell opens that pair's value over
 * time.
 */
export function CorrelationTab({ basis, onEtfs }: { basis: Basis; onEtfs: () => void }) {
  const [group, setGroup] = useState('');
  const [window, setWindow] = useState(TREND_WINDOW);
  const [others, setOthers] = useState(false);
  const [pair, setPair] = useState<readonly [string, string] | null>(null);
  const query = useCorrelation({ group, window, basis, others, pair });
  const data = query.data;
  const display = (symbol: string) =>
    data?.symbols.find((s) => s.symbol === symbol)?.display ?? symbol;
  const shown = data?.pair ?? null;

  return (
    <>
      <div className={styles.bar}>
        <GroupSelect
          label="Set"
          all="The sector ETFs and the market"
          value={group}
          onChange={(next) => {
            setGroup(next);
            setPair(null);
          }}
        />
        <label className={styles.field}>
          Window
          <select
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
        {group === '' && (
          <label className={styles.field}>
            <input
              type="checkbox"
              checked={others}
              onChange={(event) => {
                setOthers(event.target.checked);
                setPair(null);
              }}
            />
            Add the other markets&apos; indexes
          </label>
        )}
      </div>
      <div className={styles.page}>
        {query.isError && (
          <p className={styles.error} role="alert">
            {errorText(query.error)}
          </p>
        )}
        {data !== undefined && (
          <>
            {data.missing.length > 0 && (
              <p className={styles.note} role="status">
                Still downloading: {data.missing.map(symbolName).join(', ')}.
              </p>
            )}
            {data.failed.length > 0 && (
              <p className={styles.error} role="alert">
                No daily bars could be loaded for {data.failed.map(symbolName).join(', ')}.
              </p>
            )}
            {data.survivorship && <Survivorship onEtfs={onEtfs} />}
            {data.asynchronous && (
              <p className={styles.warning} role="note">
                <strong>Different closing times:</strong> this set mixes exchanges that close hours
                apart (Tel Aviv before New York). News after one close reaches the other a day
                later, so their daily correlation understates how much the markets move together.
              </p>
            )}
            <div className={styles.correlationLayout}>
              {/* Reached from the keyboard, to scroll a wide matrix with the arrows (WCAG 2.1.1). */}
              <div
                className={styles.matrixFrame}
                tabIndex={0}
                role="region"
                aria-label="Correlation matrix"
              >
                <table className={styles.matrix} aria-label="Correlation of daily returns">
                  <thead>
                    <tr>
                      <td />
                      {data.symbols.map((s) => (
                        <th key={s.symbol} scope="col">
                          {s.display}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.symbols.map((row, i) => (
                      <tr key={row.symbol}>
                        <th scope="row">{row.display}</th>
                        {data.symbols.map((column, j) => {
                          const rho = data.matrix[i]?.[j] ?? null;
                          return (
                            <td
                              key={column.symbol}
                              style={{
                                background: i === j ? undefined : diverging(rho, 1, 0, CORR),
                              }}
                            >
                              {i === j ? (
                                <span className={styles.diagonal}>{format(rho, 'ratio')}</span>
                              ) : (
                                <button
                                  type="button"
                                  className={styles.link}
                                  aria-label={`${row.display} and ${column.display}: ${format(rho, 'ratio')}`}
                                  aria-pressed={
                                    pair !== null &&
                                    pair.includes(row.symbol) &&
                                    pair.includes(column.symbol)
                                  }
                                  title={`${row.display} and ${column.display} over ${String(data.window)} sessions: show it over time`}
                                  onClick={() => {
                                    setPair([row.symbol, column.symbol]);
                                  }}
                                >
                                  {format(rho, 'ratio')}
                                </button>
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className={styles.legend} aria-hidden="true">
                  <span>−1</span>
                  <span className={styles.corrScale} />
                  <span>+1</span>
                </div>
                <p className={styles.legendText}>
                  −1 (orange): they move against each other; +1 (blue): together; near 0:
                  independently. The stronger, the deeper.
                </p>
              </div>
              <div className={styles.pair}>
                {shown === null ? (
                  <p className={styles.note}>Pick a cell to see that pair over time.</p>
                ) : (
                  <LineChart
                    time={shown.time}
                    lines={[{ name: 'ρ', values: shown.rho }]}
                    level={0}
                    domain={[-1, 1]}
                    height={300}
                    title={`Correlation of ${display(shown.a)} and ${display(shown.b)}`}
                    label={`The correlation of ${display(shown.a)} and ${display(shown.b)} over ${String(data.window)} sessions, from ${datesIn(shown.time[0] ?? '')} to ${datesIn(shown.time.at(-1) ?? '')}: ${format(shown.rho.at(-1), 'ratio')} at the end`}
                    readout={(k) =>
                      `${display(shown.a)} and ${display(shown.b)} · ${datesIn(shown.time[k] ?? '')} · ${format(shown.rho[k], 'ratio')}`
                    }
                  />
                )}
              </div>
            </div>
            <p className={styles.note}>
              {data.asOf === null
                ? 'No day that every symbol of the set has.'
                : data.days <= data.window
                  ? `The symbols of this set share only ${String(data.days)} sessions (to ${datesIn(data.asOf)}); a window of ${String(data.window)} needs ${String(data.window + 1)}. Choose a shorter window.`
                  : `Pearson's correlation of daily log returns over the last ${String(data.window)} of the ${String(data.days)} sessions every symbol has, to ${datesIn(data.asOf)}.`}
              {data.basis === 'price' &&
                basis === 'total' &&
                !query.isPlaceholderData &&
                ' Price returns for every series: the set holds an index, which pays no dividends.'}{' '}
              Explained, with the formulas, in{' '}
              <LearnLink target="correlation">Correlation</LearnLink>.
            </p>
          </>
        )}
      </div>
    </>
  );
}
