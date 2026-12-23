import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useResiduals, type ResidualRow } from '../api/sectors.ts';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { Term } from '../components/Term.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { LineChart } from './LineChart.tsx';
import styles from './Research.module.css';
import { Survivorship } from './Survivorship.tsx';

const COLUMNS = [
  'ETF',
  'β market',
  'β sector',
  'R²',
  'Residual vol/yr',
  'Half-life',
  'κ/yr',
  's-score',
];

/** The columns with a definition. */
const TERMS = new Set(['R²', 'Half-life', 's-score']);

const cells = (r: ResidualRow) => [
  r.benchmark,
  format(r.beta_market, 'ratio'),
  format(r.beta_sector, 'ratio'),
  format(r.r2, 'stat'),
  format(r.resid_vol, 'fraction'),
  r.half_life === null ? '—' : `${format(r.half_life, 'number')}d`,
  format(r.kappa, 'number'),
  format(r.s, 'ratio'),
];

/**
 * Residuals (QB1, ADR 0142): each US stock's daily returns regressed on SPY and its sector ETF
 * over Settings › Quant's window, the residual's half-life and its s-score, the stocks beyond the
 * entry level marked; a row shows its s-score and cumulative residual bar by bar.
 */
export function ResidualsTab({ onEtfs }: { onEtfs: () => void }) {
  const quant = useSettingsStore((s) => s.quant);
  const [symbol, setSymbol] = useState<string | null>(null);
  const query = useResiduals({
    window: quant.window,
    minHalfLife: quant.min_half_life,
    maxHalfLife: quant.max_half_life,
    symbol,
  });
  const data = query.data;
  const series = data?.series ?? null;
  const last = (series?.time.length ?? 0) - 1;
  const picked = data?.rows.find((r) => r.symbol === symbol);

  return (
    <div className={styles.page}>
      <Survivorship onEtfs={onEtfs} />
      {query.isError && (
        <p className={styles.error} role="alert">
          {errorText(query.error)}
        </p>
      )}
      {data !== undefined && (
        <>
          {data.missing.length > 0 && (
            <p className={styles.note} role="status">
              Still downloading: {data.missing.join(', ')}.
            </p>
          )}
          {data.failed.length > 0 && (
            <p className={styles.error} role="alert">
              No daily bars could be loaded for {data.failed.join(', ')}.
            </p>
          )}
          {series !== null && picked !== undefined && last >= 0 && (
            <>
              <LineChart
                time={series.time}
                lines={[{ name: 's', values: series.s }]}
                level={0}
                title={`${picked.display} s-score`}
                label={`${picked.display}'s s-score against ${data.market} and ${series.benchmark}, ${datesIn(series.time[0] ?? '')} to ${datesIn(series.time[last] ?? '')}: ${format(series.s[last], 'ratio')} at the end`}
                readout={(k) =>
                  `${datesIn(series.time[k] ?? '')} · s-score ${format(series.s[k], 'ratio')} (a candidate beyond ±${format(quant.entry, 'ratio')})`
                }
              />
              <LineChart
                time={series.time}
                lines={[{ name: 'residual', values: series.cumulative }]}
                level={0}
                title={`${picked.display} cumulative residual`}
                height={200}
                label={`${picked.display}'s cumulative residual return from ${datesIn(series.time[0] ?? '')}: ${format(series.cumulative[last], 'fraction')}`}
                readout={(k) =>
                  `${datesIn(series.time[k] ?? '')} · cumulative residual ${format(series.cumulative[k], 'fraction')} (what ${data.market} and ${series.benchmark} do not explain)`
                }
              />
            </>
          )}
          {data.rows.length === 0 ? (
            <p className={styles.note}>No US stock of the universe has a sector ETF.</p>
          ) : (
            <table className={styles.table} aria-label="Residuals by stock">
              <thead>
                <tr>
                  <th scope="col">Stock</th>
                  {COLUMNS.map((c) => (
                    <th key={c} scope="col">
                      {TERMS.has(c) ? <Term>{c}</Term> : c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r) => (
                  <tr
                    key={r.symbol}
                    className={
                      r.s !== null && Math.abs(r.s) >= quant.entry ? styles.candidate : undefined
                    }
                  >
                    <th scope="row">
                      <button
                        type="button"
                        className={styles.link}
                        data-symbol-menu={r.symbol}
                        aria-pressed={r.symbol === symbol}
                        onClick={() => {
                          setSymbol(r.symbol === symbol ? null : r.symbol);
                        }}
                      >
                        {r.display}
                      </button>{' '}
                      <span className={styles.name}>{r.name}</span>
                    </th>
                    {cells(r).map((text, i) => (
                      <td key={COLUMNS[i]} data-digits={COLUMNS[i] === 'R²' ? true : undefined}>
                        {text}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className={styles.note}>
            Daily dividend-adjusted returns over {format(data.window, 'count')} days; the s-score is
            shown only where the residual&apos;s half-life is {format(data.min_half_life, 'number')}{' '}
            to {format(data.max_half_life, 'number')} days (Settings › Quant). A candidate (bold) is
            beyond ±{format(quant.entry, 'ratio')}; a stock is not cheap because its s-score is low.{' '}
            <LearnLink target="residual-mean-reversion">Residual mean reversion</LearnLink>
          </p>
        </>
      )}
    </div>
  );
}
