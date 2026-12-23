import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { familyFrom, familyParams } from '../api/calc.ts';
import { errorText } from '../api/client.ts';
import { isStopped, type JobProgress } from '../api/jobs.ts';
import {
  runEtfGrid,
  useEtfLab,
  type EtfLabGrid,
  type EtfLabQuery,
  type EtfLabRow,
  type EtfMethod,
} from '../api/sectors.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { FamilySummary } from '../components/FamilySummary.tsx';
import { FamilyVerdict } from '../components/FamilyVerdict.tsx';
import { format } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { symbolName } from '../components/symbolName.ts';
import { Term } from '../components/Term.tsx';
import { PlannerProgress } from '../planner/PlannerProgress.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { CONSTRAINED_NAMES as NAMES } from './methodNames.ts';
import styles from './Research.module.css';

/** Against 1/N or the ETF, in words: never by colour alone. */
function against(beats: boolean | null | undefined, what: string): string {
  if (beats == null) return 'Not enough data';
  return beats ? `Beats ${what}` : `Does not beat ${what}`;
}

/** The methods that read λ (the backend's ``etf_lab.WITH_LAMBDA``): null there is ∞. */
const WITH_LAMBDA: ReadonlySet<EtfMethod> = new Set(['optimum', 'capped', 'l1', 'l2', 'turnover']);

function lambda(row: EtfLabGrid['rows'][number]): string {
  if (!WITH_LAMBDA.has(row.method)) return '—';
  return row.risk_aversion == null ? '∞' : format(row.risk_aversion, 'ratio');
}

/** The current settings' summary: who beat 1/N and the ETF net of costs, in words. */
function summary(rows: EtfLabRow[], etf: string): string {
  const walked = rows.filter((r) => r.walked && r.method !== 'equal');
  const equal = walked.filter((r) => r.beats_equal === true).map((r) => NAMES[r.method]);
  const etfs = rows.filter((r) => r.beats_etf === true).map((r) => NAMES[r.method]);
  const vsEqual =
    equal.length === 0
      ? `None of the ${format(walked.length, 'count')} methods beats 1/N's Sharpe ratio net of costs.`
      : `${equal.join(', ')} beat 1/N's Sharpe ratio net of costs; ${format(walked.length - equal.length, 'count')} of ${format(walked.length, 'count')} do not.`;
  const vsEtf =
    etfs.length === 0
      ? ` None beats ${etf}.`
      : ` ${etfs.join(', ')} beat ${etf}'s Sharpe ratio over the same days.`;
  return vsEqual + vsEtf + ' Over one history: read the deflated Sharpe beside each.';
}

/**
 * The ETF lab (QB2b, ADR 0145): an ETF against the optimum of its parts, each method walked
 * forward on Settings › Quant's settings net of the backtester's costs, with its tracking error,
 * active share against the ETF's style weights, turnover and effective holdings; the ETF's style
 * analysis and the returns its weights imply; and every setting at once in the background, each a
 * trial judged by the deflated Sharpe. Candidates to study, not trades.
 */
export function EtfLabTab() {
  const quant = useSettingsStore((s) => s.quant);
  const calculations = useSettingsStore((s) => s.calculations);
  const [set, setSet] = useState<string | null>(null); // null: the first the universe has
  const query: EtfLabQuery = {
    set,
    window: quant.cov_window,
    estimator: quant.cov_estimator,
    ewma_lambda: quant.ewma_lambda,
    risk_aversion: quant.risk_aversion,
    mean: quant.mean,
    cap: quant.cap,
    l1_limit: quant.l1_limit,
    l2: quant.l2,
    turnover_cost: quant.turnover_cost,
  };
  const lab = useEtfLab(query);
  const client = useQueryClient();
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const data = lab.data;
  const etf = data?.etf?.display ?? 'the ETF';
  const saved = data?.saved ?? null;
  // QB3: the family tests are not in the grid's settings key, so their own settings are compared.
  const staleFamily =
    saved?.vs_etf != null &&
    JSON.stringify(saved.vs_etf.params) !== JSON.stringify(familyFrom(quant, calculations));

  const run = () => {
    controller.current?.abort();
    const next = new AbortController();
    controller.current = next;
    setRunning(true);
    setRunError(null);
    setProgress(null);
    runEtfGrid(
      { ...query, set: data?.set ?? set, ...familyParams() },
      { signal: next.signal, onProgress: setProgress },
    )
      .then(() => client.invalidateQueries({ queryKey: ['sectors', 'etf-lab'] }))
      .catch((cause: unknown) => {
        if (!isStopped(cause)) setRunError(errorText(cause));
      })
      .finally(() => {
        if (controller.current === next) {
          controller.current = null;
          setRunning(false);
        }
      });
  };

  return (
    <>
      <div className={styles.bar}>
        <label className={styles.field}>
          Set
          <select
            value={data?.set ?? set ?? ''}
            onChange={(event) => {
              setSet(event.target.value);
            }}
          >
            {(data?.sets ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className={styles.page}>
        {lab.isError && (
          <p className={styles.error} role="alert">
            {errorText(lab.error)}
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
            <p className={styles.warning} role="note">
              <strong>Paper only:</strong> each method is estimated on the past window, held a month
              and walked forward net of Settings › Backtests&apos; commission and slippage
              {data.cost > 0 && ` (${format(data.cost, 'fraction')} of each trade's value)`}, the
              short legs paying {format(data.borrow, 'fraction')} a year to borrow; a book whose
              value reaches zero is Ruined (−100% that day, flat after). Candidates to study, not a
              recommendation to buy.
            </p>
            {data.survivorship && (
              <p className={styles.warning} role="note">
                <strong>Survivorship:</strong> the members are today&apos;s, chosen in 2026, so over
                past years their portfolios look better than they were; {etf} held whatever its
                index held at the time. They are also only a part of it: the style analysis below
                says how much of {etf} they explain.
              </p>
            )}
            {data.note !== null ? (
              <p className={styles.note}>{data.note}.</p>
            ) : (
              <>
                <p className={styles.note} role="status">
                  {summary(data.rows, etf)}
                </p>
                <div className={styles.matrixFrame} tabIndex={0} role="region" aria-label="Methods">
                  <table
                    className={styles.table}
                    aria-label={`${etf} against the portfolios of its members`}
                  >
                    <thead>
                      <tr>
                        <th scope="col">Portfolio</th>
                        <th scope="col">Return/yr</th>
                        <th scope="col">Vol/yr</th>
                        <th scope="col">Sharpe</th>
                        <th scope="col">
                          <Term>Deflated</Term>
                        </th>
                        <th scope="col">
                          <Term>Tracking error</Term>
                        </th>
                        <th scope="col">
                          <Term>Active share</Term>
                        </th>
                        <th scope="col">Turnover/yr</th>
                        <th scope="col">Costs/yr</th>
                        <th scope="col">Holdings</th>
                        <th scope="col">Against 1/N</th>
                        <th scope="col">Against {etf}</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <th scope="row">{etf}</th>
                        <td>{format(data.etf_record?.mean, 'fraction')}</td>
                        <td>{format(data.etf_record?.vol, 'fraction')}</td>
                        <td>{format(data.etf_record?.sharpe, 'ratio')}</td>
                        <td colSpan={8} className={styles.note}>
                          Held over the same days
                        </td>
                        <td>The benchmark</td>
                      </tr>
                      {data.rows.map((r) =>
                        r.walked ? (
                          <tr key={r.method}>
                            <th scope="row">
                              {NAMES[r.method]}
                              {r.ruined && ' · Ruined'}
                            </th>
                            <td>{format(r.mean, 'fraction')}</td>
                            <td>{format(r.vol, 'fraction')}</td>
                            <td>{format(r.sharpe, 'ratio')}</td>
                            <td>{format(r.deflated, 'ratio')}</td>
                            <td>{format(r.tracking_error, 'fraction')}</td>
                            <td>{format(r.active_share, 'fraction')}</td>
                            <td>{format(r.turnover, 'fraction')}</td>
                            <td>{format(r.cost, 'fraction')}</td>
                            <td>{format(r.holdings, 'ratio')}</td>
                            <td>
                              {r.method === 'equal'
                                ? 'The benchmark'
                                : against(r.beats_equal, '1/N')}
                            </td>
                            <td>{against(r.beats_etf, etf)}</td>
                          </tr>
                        ) : (
                          <tr key={r.method}>
                            <th scope="row">{NAMES[r.method]}</th>
                            <td colSpan={11} className={styles.note}>
                              Walked forward only in Every setting below (its solver is the
                              slowest).
                            </td>
                          </tr>
                        ),
                      )}
                    </tbody>
                  </table>
                </div>
                {data.deflated_note !== null && (
                  <p className={styles.note}>{data.deflated_note}.</p>
                )}
                {data.style !== null && (
                  <>
                    <h3 className={styles.subhead}>Style analysis and implied returns</h3>
                    <div
                      className={styles.matrixFrame}
                      tabIndex={0}
                      role="region"
                      aria-label="Style"
                    >
                      <table
                        className={styles.table}
                        aria-label={`${etf}'s style weights and the returns they imply`}
                      >
                        <thead>
                          <tr>
                            <th scope="col">Member</th>
                            <th scope="col">Style weight</th>
                            <th scope="col">Implied return/yr</th>
                            <th scope="col">Window&apos;s mean/yr</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.members.map((m, i) => (
                            <tr key={m.symbol}>
                              <th scope="row">{m.display}</th>
                              <td>{format(data.style?.weights[i], 'fraction')}</td>
                              <td>{format(data.style?.implied[i], 'fraction')}</td>
                              <td>{format(data.style?.mean[i], 'fraction')}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <p className={styles.note}>
                      The long-only mix of the members closest to {etf}&apos;s returns over the last{' '}
                      {format(data.periods, 'count')} {data.grid === 'weekly' ? 'weeks' : 'days'}{' '}
                      (Sharpe 1992) explains{' '}
                      <span data-digits>{format(data.style.r2, 'stat')}</span> of its variance (R²;
                      below 0 the members explain less than their average would). To{' '}
                      {data.as_of === null ? '—' : datesIn(data.as_of)}, walked from{' '}
                      {data.start === null ? '—' : datesIn(data.start)}.
                    </p>
                  </>
                )}
                <h3 className={styles.subhead}>Every setting</h3>
                <p className={styles.note}>
                  Each method at every window and λ, walked over up to ten years (the table above
                  walks the last three): each one is a trial of {etf}, so the deflated Sharpe counts
                  them all.{' '}
                  <LearnLink target="constrained-portfolios">Constrained portfolios</LearnLink>
                </p>
                <div className={styles.bar}>
                  <Button size="sm" onClick={run} disabled={running}>
                    Run every setting
                  </Button>
                </div>
                {running && (
                  <PlannerProgress
                    label="Every setting"
                    progress={progress}
                    onCancel={() => {
                      controller.current?.abort();
                    }}
                  />
                )}
                {runError !== null && (
                  <p className={styles.error} role="alert">
                    {runError}
                  </p>
                )}
                {saved === null ? (
                  <p className={styles.note}>Not run yet for this set.</p>
                ) : (
                  <>
                    <p className={styles.note}>
                      Run {datesIn(saved.computed_at.slice(0, 10))} on the bars to{' '}
                      {saved.as_of === null ? '—' : datesIn(saved.as_of)}, walked from{' '}
                      {saved.start === null ? '—' : datesIn(saved.start)}; {etf}&apos;s Sharpe ratio{' '}
                      {format(saved.etf.sharpe, 'ratio')} over the same days;{' '}
                      {format(saved.trials, 'count')} trials so far.
                    </p>
                    {(!data.saved_matches || staleFamily) && (
                      <p className={styles.warning} role="note">
                        <strong>Other settings:</strong> this run used other settings than Settings
                        › Quant&apos;s now
                        {data.saved_matches && ' (its tests on the family)'}; run every setting
                        again to see these.
                      </p>
                    )}
                    <div
                      className={styles.matrixFrame}
                      tabIndex={0}
                      role="region"
                      aria-label="Every setting"
                    >
                      <table className={styles.table} aria-label="Every setting's walk">
                        <thead>
                          <tr>
                            <th scope="col">Portfolio</th>
                            <th scope="col">Window</th>
                            <th scope="col">λ</th>
                            <th scope="col">Return/yr</th>
                            <th scope="col">Vol/yr</th>
                            <th scope="col">Sharpe</th>
                            <th scope="col">Deflated</th>
                            <th scope="col">Against 1/N</th>
                            <th scope="col">Against {etf}</th>
                            <th scope="col">Family vs 1/N</th>
                            <th scope="col">Family vs {etf}</th>
                          </tr>
                        </thead>
                        <tbody>
                          {saved.rows.map((r, i) => (
                            <tr key={`${r.method}:${String(r.window)}:${lambda(r)}`}>
                              <th scope="row">
                                {NAMES[r.method]}
                                {r.ruined && ' · Ruined'}
                              </th>
                              <td>{r.method === 'equal' ? '—' : format(r.window, 'count')}</td>
                              <td>{lambda(r)}</td>
                              <td>{format(r.mean, 'fraction')}</td>
                              <td>{format(r.vol, 'fraction')}</td>
                              <td>{format(r.sharpe, 'ratio')}</td>
                              <td>{format(r.deflated, 'ratio')}</td>
                              <td>
                                {r.method === 'equal'
                                  ? 'The benchmark'
                                  : against(r.beats_equal, '1/N')}
                              </td>
                              <td>{against(r.beats_etf, etf)}</td>
                              <td>
                                {r.method === 'equal' ? (
                                  'The benchmark'
                                ) : (
                                  <FamilyVerdict row={saved.vs_equal?.rows[i]} />
                                )}
                              </td>
                              <td>
                                <FamilyVerdict row={saved.vs_etf?.rows[i]} />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {saved.vs_etf != null && (
                      <FamilySummary f={saved.vs_etf} against={etf} className={styles.note} />
                    )}
                    {saved.vs_equal != null && (
                      <FamilySummary f={saved.vs_equal} className={styles.note} />
                    )}
                  </>
                )}
              </>
            )}
          </>
        )}
      </div>
    </>
  );
}
