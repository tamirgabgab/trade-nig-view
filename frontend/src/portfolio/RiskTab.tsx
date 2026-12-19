import { errorText } from '../api/client.ts';
import { useLedgerRisk, type LedgerCheck } from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { format, formatFraction } from '../components/formatNumber.ts';
import planner from '../planner/Planner.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

const RULES: Record<LedgerCheck['rule'], string> = {
  holding: 'Largest holding',
  currency: 'Largest currency',
  sector: 'Largest sector',
  var_share: 'Largest share of the VaR (Normal)',
  top5: 'The five largest together',
};

/**
 * The real portfolio's risk (XY15, ADR 0194): QB2's VaR and ES a day ahead in shekels, Normal
 * and filtered historical simulation, each holding's part, what is left out, and the five
 * warnings, each with its number against its threshold (Settings › Portfolio).
 */
export function RiskTab() {
  const portfolio = useSettingsStore((s) => s.portfolio);
  const quant = useSettingsStore((s) => s.quant);
  const query = useLedgerRisk([
    portfolio,
    quant.cov_window,
    quant.cov_estimator,
    quant.ewma_lambda,
  ]);
  const data = query.data;
  const shekels = (v: number | null | undefined) =>
    v === null || v === undefined ? null : v * (data?.covered ?? 0);
  return (
    <div aria-label="Risk">
      {query.error !== null && (
        <p className={styles.error} role="alert">
          {errorText(query.error)}
        </p>
      )}
      {(data?.warnings ?? []).map((w) => (
        <p key={w} className={styles.warning}>
          {w}
        </p>
      ))}
      {data !== undefined && (
        <>
          <section className={styles.section} aria-label="Warnings">
            <h2 className={styles.heading}>Warnings</h2>
            <table className={planner.table} aria-label="Warning rules">
              <thead>
                <tr>
                  <th scope="col">Rule</th>
                  <th scope="col">Largest</th>
                  <th scope="col" className={styles.num}>
                    Now
                  </th>
                  <th scope="col" className={styles.num}>
                    Threshold
                  </th>
                  <th scope="col">State</th>
                </tr>
              </thead>
              <tbody>
                {data.checks.map((c) => (
                  <tr key={c.rule}>
                    <th scope="row">{RULES[c.rule]}</th>
                    <td>{c.name ?? '—'}</td>
                    <td className={styles.num}>{formatFraction(c.value)}</td>
                    <td className={styles.num}>{formatFraction(c.threshold)}</td>
                    <td>
                      {c.fired ? (
                        <Badge tone="warning" title={c.over.join(', ')}>
                          Above
                        </Badge>
                      ) : (
                        'Within'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
          <section className={styles.section} aria-label="Value at risk">
            <h2 className={styles.heading}>Value at risk, a day ahead</h2>
            {data.note !== null && <p className={styles.note}>{data.note}</p>}
            {data.var_normal !== null && (
              <>
                <table className={planner.table} aria-label="VaR and ES">
                  <thead>
                    <tr>
                      <th scope="col">Method</th>
                      <th scope="col" className={styles.num}>
                        VaR
                      </th>
                      <th scope="col" className={styles.num}>
                        ES
                      </th>
                      <th scope="col" className={styles.num}>
                        VaR (₪)
                      </th>
                      <th scope="col" className={styles.num}>
                        ES (₪)
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {(
                      [
                        ['Normal', data.var_normal, data.es_normal],
                        ['Filtered historical', data.var_historical, data.es_historical],
                      ] as const
                    ).map(([name, v, es]) => (
                      <tr key={name}>
                        <th scope="row">{name}</th>
                        <td className={styles.num}>{formatFraction(v)}</td>
                        <td className={styles.num}>{formatFraction(es)}</td>
                        <td className={styles.num}>{money(shekels(v), 'ILS')}</td>
                        <td className={styles.num}>{money(shekels(es), 'ILS')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className={styles.note}>
                  At {format(data.level * 100, 'percent')}: the loss exceeded one day in{' '}
                  {format(1 / (1 - data.level), 'count')}. {format(data.periods, 'count')} daily
                  returns, {data.start} to {data.end}, in shekels (a dollar holding with the
                  dollar&apos;s move). Measured {money(data.covered, 'ILS')}, of it{' '}
                  {money(data.riskless, 'ILS')} shekel cash.
                </p>
                <table className={planner.table} aria-label="Each holding's part">
                  <thead>
                    <tr>
                      <th scope="col">Holding</th>
                      <th scope="col" className={styles.num}>
                        Value
                      </th>
                      <th scope="col" className={styles.num}>
                        Weight
                      </th>
                      <th scope="col" className={styles.num}>
                        Part of the VaR (Normal)
                      </th>
                      <th scope="col" className={styles.num}>
                        Part (filtered historical)
                      </th>
                      <th scope="col" className={styles.num}>
                        Share of the VaR
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.lines.map((x) => (
                      <tr key={x.name}>
                        <th scope="row">{x.name}</th>
                        <td className={styles.num}>{money(x.value, 'ILS')}</td>
                        <td className={styles.num}>{formatFraction(x.weight)}</td>
                        <td className={styles.num}>{formatFraction(x.normal)}</td>
                        <td className={styles.num}>{formatFraction(x.historical)}</td>
                        <td className={styles.num}>
                          {formatFraction(
                            data.var_normal !== null && data.var_normal > 0
                              ? x.normal / data.var_normal
                              : null,
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
            {data.excluded.length > 0 && (
              <section aria-label="Left out of the VaR">
                <h3 className={styles.heading}>Left out</h3>
                <ul className={styles.list}>
                  {data.excluded.map((e) => (
                    <li key={`${e.name}-${e.reason}`}>
                      {e.name} ({money(e.value, 'ILS')}): {e.reason}
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </section>
        </>
      )}
    </div>
  );
}
