import type { CSSProperties } from 'react';

import { errorText } from '../api/client.ts';
import { useSweep, type SweepCell, type SweepQuery } from '../api/evaluate.ts';
import { CalcNote } from './CalcNote.tsx';
import styles from './BacktestPanel.module.css';
import { shade } from './equityCurve.ts';
import { metricLabel, metricText, trialsText } from './evaluationText.ts';
import f from './ForecastPanel.module.css';
import { FamilyStaleNote } from './FamilyStaleNote.tsx';
import { FamilySummary } from './FamilySummary.tsx';
import { familyVerdict } from './familyText.ts';
import { FamilyVerdict } from './FamilyVerdict.tsx';
import { formatFraction } from './formatNumber.ts';
import { datesIn } from './calendar.ts';
import { symbolName } from './symbolName.ts';

/**
 * A sweep's grid (B4): the chosen metric of every point, green above zero and red below (the
 * strongest at the largest), the best point outlined; under it its neighbours, the probability of
 * backtest overfitting and the Deflated Sharpe among the trials; QB3 (ADR 0147): the points as one
 * family against buy-and-hold, and whether the best survives it, in words.
 */
export function SweepResults({ query }: { query: SweepQuery }) {
  const result = useSweep(query);
  const r = result.data;
  if (result.isFetching && r === undefined) {
    return (
      <p className={f.note} role="status">
        Sweeping the grid: every point on the same bars, seconds…
      </p>
    );
  }
  if (result.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(result.error)}
      </p>
    );
  }
  if (r === undefined) return null;
  const [rows, cols] = [r.axes[0], r.axes[1]];
  const width = cols?.values.length ?? 1;
  const value = (c: SweepCell | undefined) =>
    c?.metrics === null || c?.metrics === undefined ? null : c.metrics[r.metric];
  const full = Math.max(...r.cells.map((c) => Math.abs(value(c) ?? 0)), 1e-12);
  const best = r.best === null ? undefined : r.cells[r.best];
  const label = metricLabel(r.metric);
  const point = (c: SweepCell) =>
    r.axes.map((a, i) => `${a.what} ${String(c.values[i])}`).join(', ');

  return (
    <>
      <CalcNote calc={r.calc} />
      <table className={`${f.table} ${styles.grid} ${styles.wide}`} aria-label="Sweep">
        <thead>
          <tr>
            <th scope="col">
              {rows?.what ?? ''}
              {cols === undefined ? '' : ` \\ ${cols.what}`}
            </th>
            {(cols?.values ?? [null]).map((v) => (
              <th key={String(v)} scope="col">
                {v === null ? label : v}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(rows?.values ?? []).map((v, i) => (
            <tr key={v}>
              <th scope="row">{v}</th>
              {r.cells.slice(i * width, (i + 1) * width).map((c, j) => {
                const x = value(c);
                const { tone, strength } = shade(x, full);
                const style = {
                  '--shade': `${String(Math.round(strength * 70))}%`,
                } as CSSProperties;
                const at = i * width + j;
                return (
                  <td
                    key={j}
                    className={`${styles[tone] ?? ''} ${at === r.best ? styles.best : ''}`}
                    style={style}
                    title={
                      c.metrics === null
                        ? `${point(c)}: ${c.error ?? 'not run'}`
                        : `${point(c)}: ${label} ${metricText(r.metric, x)}, net annual return ${formatFraction(c.metrics.cagr)}, ${String(c.metrics.trades)} trades${r.family === null || r.family === undefined ? '' : `; ${familyVerdict(r.family.rows[at])}`}`
                    }
                    aria-current={at === r.best ? 'true' : undefined}
                  >
                    {c.metrics === null ? '×' : metricText(r.metric, x)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {best?.metrics !== undefined && best.metrics !== null && (
        <p className={f.note}>
          Best {label}: {point(best)}, {metricText(r.metric, value(best))} (buy-and-hold:{' '}
          {metricText(r.metric, r.buy_and_hold[r.metric])}); its neighbours averaged{' '}
          {metricText(r.metric, r.neighbors)}.{' '}
          {r.pbo === null
            ? ''
            : `Probability of backtest overfitting ${formatFraction(r.pbo)} (CSCV: how often the best point of one half of the bars did no better than the median in the other). `}
          {trialsText(r.trials, r.deflated_sharpe, r.symbol)}
          {r.idea === null ? '' : ` Saved as the idea “${r.idea.idea.name}” in Ideas.`}
        </p>
      )}
      {r.family !== null && r.family !== undefined && (
        <>
          {r.best !== null && (
            <p className={f.note}>
              The best point against buy-and-hold: <FamilyVerdict row={r.family.rows[r.best]} />.
            </p>
          )}
          <FamilySummary f={r.family} className={f.note} />
          <FamilyStaleNote params={r.family.params} />
        </>
      )}
      {r.best === null && r.cells.some((c) => c.metrics !== null) && (
        <p className={f.note} role="status">
          No point has a {label} (no trades, or a flat run): there is no best point, and none was
          saved as an idea.
        </p>
      )}
      <p className={f.note}>
        {r.cells.length} points on {symbolName(r.symbol)}, {datesIn(r.first)} to {datesIn(r.last)} (
        {r.bars} {r.interval} bars), all on the same bars: a sweep shows how fragile the numbers
        are, not how they do on unseen bars (the walk-forward does).
      </p>
    </>
  );
}
