import type { EquityCompare, EquityCompareResult } from '../api/equityCompare.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { day } from './equitySweepCase.ts';
import { format } from './formatNumber.ts';
import styles from './ForecastPanel.module.css';
import { EQUITY_LABELS } from './useEquityCompareChart.ts';

type Buyer = EquityCompareResult['espp'];

/** The Equity compare panel's card: the three buyers on the bar under the crosshair (ES3a). */
export function EquityCard({
  result,
  error,
  settings: s,
  at,
  currency,
}: {
  result: EquityCompareResult | null;
  error: string | null;
  settings: EquityCompare;
  /** The bar under the crosshair, else a sweep case's sale (ES3c), else the chart's last (a
   *  replay's cursor). */
  at: string | number | undefined;
  currency: string | undefined;
}) {
  if (result === null) {
    return error === null ? null : (
      <p className={styles.empty} role="alert">
        No comparison: {error}
      </p>
    );
  }
  const seconds = at === undefined ? Infinity : barSeconds(at);
  // Before the purchase: the purchase day itself.
  const i = Math.max(
    result.time.findLastIndex((t) => t <= seconds),
    0,
  );
  const t = result.time[i] ?? result.t0;
  const money = (v: number | null | undefined) =>
    format(v, 'money', currency === undefined ? {} : { currency });
  const frac = (v: number | null | undefined) => format(v, 'fraction');
  const buyers = [
    ['regular', result.regular],
    ['espp', result.espp],
    ...(result.rsu === null ? [] : [['rsu', result.rsu] as const]),
  ] as const;
  const after = t >= result.capital_time;
  const breakeven = after ? result.espp_breakeven.net_after : result.espp_breakeven.net_before;
  const espp = s.net ? result.espp.net : result.espp.gross;
  const regular = s.net ? result.regular.net : result.regular.gross;
  const esppPct = s.net ? result.espp.net_pct : result.espp.gross_pct;
  const regularPct = s.net ? result.regular.net_pct : result.regular.gross_pct;
  const ahead = (espp[i] ?? 0) - (regular[i] ?? 0);
  const aheadPoints = ((esppPct[i] ?? 0) - (regularPct[i] ?? 0)) * 100;
  return (
    <section className={styles.section} aria-label="Equity compare card">
      <h3 className={styles.heading}>
        {day(t)}: {format(result.days[i], 'count')} days held
      </h3>
      <div className={styles.scroll}>
        <table className={styles.table} aria-label="The three buyers">
          <thead>
            <tr>
              <th scope="col" />
              {buyers.map(([id]) => (
                <th key={id} scope="col">
                  {EQUITY_LABELS[id]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(
              [
                ['Cost', (b) => money(b.cost)],
                ['Value', (b) => money(b.value[i])],
                ['Gross', (b) => money(b.gross[i])],
                ['Gross %', (b) => frac(b.gross_pct[i])],
                ['Net', (b) => money(b.net[i])],
                ['Net %', (b) => frac(b.net_pct[i])],
                ['Annual net %', (b) => frac(b.annual_net[i])],
              ] satisfies [string, (b: Buyer) => string][]
            ).map(([label, cell]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {buyers.map(([id, b]) => (
                  <td key={id}>{cell(b)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.summary}>
        Tax track: {after ? 'after' : 'before'} the 24 months ({after ? 'from' : 'until'}{' '}
        {day(result.capital_time)}
        {result.rsu_capital_time !== result.capital_time &&
          `; the RSU's ${t >= result.rsu_capital_time ? 'from' : 'until'} ${day(result.rsu_capital_time)}`}
        )
        {result.vest_time !== null &&
          ` · RSU ${t >= result.vest_time ? 'vested' : 'unvested'} (vests ${day(result.vest_time)})`}
        .
      </p>
      <p className={styles.summary}>
        ESPP ahead by {money(ahead)} ({format(aheadPoints, 'number', { signed: true })} pp,{' '}
        {s.net ? 'net' : 'gross'}). Break-even ({frac(s.p)}):{' '}
        {money(s.net ? breakeven : result.espp_breakeven.gross)}.
      </p>
    </section>
  );
}
