import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { isStopped, type JobProgress } from '../api/jobs.ts';
import {
  runRelations,
  useRelations,
  useRelationsMap,
  useRelationsSeries,
  useStockFactors,
  type BreakRow,
} from '../api/relations.ts';
import { Network } from 'lucide-react';

import { Button } from '../components/Button.tsx';
import { EmptyState } from '../components/EmptyState.tsx';
import { useResearchUniverse } from '../api/researchUniverse.ts';
import { datesIn } from '../components/calendar.ts';
import { computedAgo } from '../components/formatClock.ts';
import { FactorExposureCard } from '../components/FactorExposureCard.tsx';
import { format } from '../components/formatNumber.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { VirtualTable } from '../components/VirtualTable.tsx';
import { PlannerProgress } from '../planner/PlannerProgress.tsx';
import { LineChart } from './LineChart.tsx';
import styles from './Research.module.css';
import { SectorDot } from './SectorDot.tsx';
import { TreeMap } from './TreeMap.tsx';

const ORDER: Record<BreakRow['state'], number> = { break: 0, outside: 1, inside: 2, no_range: 3 };
const STATE: Record<BreakRow['state'], string> = {
  break: 'Break',
  outside: 'Below its range',
  inside: 'Inside',
  no_range: 'No range yet',
};
const count = (n: number | null | undefined) => format(n, 'count');
const ratio = (x: number | null | undefined) => format(x, 'ratio');

/**
 * The relationships lab (QB5, ADR 0149): the research universe's correlation matrix, denoised by
 * Marchenko-Pastur, its clusters and a group's minimum spanning tree; each stock's correlation
 * with its sector ETF against its own conformal range (a break: below it, past the FDR over the scan);
 * a stock's factor exposure. Read from the stored run; Recompute runs it again (it also runs by
 * itself after each close).
 */
export function RelationsTab() {
  const lab = useRelations();
  const zone = useDisplayTimeZone();
  const universe = useResearchUniverse().data;
  const client = useQueryClient();
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const [group, setGroup] = useState<string | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const data = lab.data;
  const r = data?.result ?? null;

  const run = () => {
    if (controller.current !== null) return;
    const next = new AbortController();
    controller.current = next;
    setRunning(true);
    setRunError(null);
    setProgress(null);
    runRelations({ signal: next.signal, onProgress: setProgress })
      .catch((cause: unknown) => {
        if (!isStopped(cause)) setRunError(errorText(cause));
      })
      .finally(() => {
        controller.current = null;
        setRunning(false);
        void client.invalidateQueries({ queryKey: ['relations'] });
      });
  };
  // A run already going (the nightly one): followed as if Recompute was pressed (it joins it).
  const going = data?.job?.id;
  useEffect(() => {
    if (going !== undefined) run();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per run found
  }, [going]);

  const groupId = group ?? data?.groups[0]?.id ?? null;
  const map = useRelationsMap(groupId, r?.computed_at);
  const rows = [...(r?.breaks ?? [])].sort(
    (a, b) => ORDER[a.state] - ORDER[b.state] || (a.p ?? 1) - (b.p ?? 1),
  );
  const symbol = picked ?? rows[0]?.symbol ?? null;
  const series = useRelationsSeries(symbol, r?.computed_at);
  const factors = useStockFactors(symbol);
  const broken = rows.filter((x) => x.state === 'break').length;
  const s = series.data;

  return (
    <div className={styles.page}>
      {lab.isError && (
        <p className={styles.error} role="alert">
          {errorText(lab.error)}
        </p>
      )}
      {r !== null && (
        <div className={styles.bar}>
          <Button variant="primary" onClick={run} disabled={running}>
            Recompute
          </Button>
          <span className={styles.note}>
            {datesIn(
              `Computed ${computedAgo(r.computed_at, zone)} on the bars to ${r.as_of}; it runs again by itself after each close.`,
            )}
          </span>
        </div>
      )}
      {running && (
        <PlannerProgress
          label="Relationships"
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
      {data?.stale === true && (
        <p className={styles.warning} role="note">
          Settings › Quant changed since this run: Recompute to use them.
        </p>
      )}
      {lab.isPending && (
        <p className={styles.note} role="status">
          Reading the stored run…
        </p>
      )}
      {!lab.isPending && r === null && (
        <EmptyState
          icon={<Network size={24} />}
          action={{
            label: 'Recompute',
            onClick: run,
            blocked: running ? 'Computing now: the progress is above.' : null,
          }}
        >
          Not computed yet: it also runs by itself after each close.
        </EmptyState>
      )}
      {r !== null && (
        <>
          <dl className={styles.facts} aria-label="The run">
            <dt>Stocks</dt>
            <dd>
              {datesIn(
                `${count(r.stocks)}; ${count(r.members)} members of the S&P 500 on ${r.as_of}${universe === undefined ? '' : ` (by the membership file as of ${universe.as_of})`}`,
              )}
            </dd>
            <dt>Matrix</dt>
            <dd>
              {`${r.source === 'returns' ? 'Returns' : 'Residuals (QB1)'} over ${count(r.window)} days, denoised: ${count(r.signals)} eigenvalues above λ+ = ${ratio(r.edge)}`}
            </dd>
            <dt>Breaks</dt>
            <dd data-digits>
              {`${count(broken)} of ${count(rows.length)}: below a one-sided ${format(r.coverage, 'fraction')} range over ${count(r.break_window)} days, ${r.fdr_method.toUpperCase()} q ≤ ${format(r.fdr_q, 'stat')}`}
            </dd>
            <dt>Coverage</dt>
            <dd>
              {r.measured === 0
                ? '—'
                : `${format(r.covered / r.measured, 'fraction')} of the last year's days inside their range (aimed at ${format(r.coverage, 'fraction')})`}
            </dd>
            {r.left_out.length > 0 && (
              <>
                <dt>Left out</dt>
                <dd>{r.left_out.map((l) => `${count(l.count)}, ${l.reason}`).join('; ')}</dd>
              </>
            )}
          </dl>
          <p className={styles.note}>
            Survivorship: the matrix and the breaks hold the members on the run&apos;s last day (and
            the trading stocks), so a member that left before it is not in them
            {universe?.past_missing_share == null
              ? '.'
              : `; ${format(universe.past_missing_share, 'fraction')} of the ${count(universe.past)} past members are missing.`}
          </p>
          <p className={styles.note}>
            Candidates to study, not trades: a correlation is no cause, and a break says the stock
            moves apart from its sector, not which way it goes next.{' '}
            <LearnLink target="relationships">How it is computed</LearnLink>
          </p>

          <h3 className={styles.subhead}>The map</h3>
          <div className={styles.bar}>
            <label className={styles.field}>
              Group
              <select
                value={groupId ?? ''}
                onChange={(event) => {
                  setGroup(event.target.value);
                }}
              >
                {(data?.groups ?? []).map((g) => (
                  <option key={g.id} value={g.id}>
                    {`${g.label} (${count(g.size)})`}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {map.isError && (
            <p className={styles.error} role="alert">
              {errorText(map.error)}
            </p>
          )}
          {map.data !== undefined &&
            (map.data.nodes.length < 2 ? (
              <p className={styles.note}>Fewer than two of its stocks are in the matrix.</p>
            ) : (
              <>
                <TreeMap
                  map={map.data}
                  selected={symbol}
                  onSelect={(next) => {
                    setPicked(next);
                  }}
                />
                {map.data.size > map.data.nodes.length && (
                  <p className={styles.note}>
                    {`${count(map.data.nodes.length)} of its ${count(map.data.size)} stocks: the most connected in its tree (Settings › Quant's map nodes).`}
                  </p>
                )}
              </>
            ))}

          <h3 className={styles.subhead}>Clusters</h3>
          <div className={styles.matrixFrame} tabIndex={0} role="region" aria-label="Clusters">
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Cluster</th>
                  <th scope="col">Stocks</th>
                  <th scope="col">Mean ρ</th>
                  <th scope="col">Sectors</th>
                </tr>
              </thead>
              <tbody>
                {r.clusters.map((c) => (
                  <tr key={c.id}>
                    <th scope="row">
                      <button
                        type="button"
                        className={styles.inline}
                        onClick={() => {
                          setGroup(`cluster:${String(c.id)}`);
                        }}
                      >
                        {`Cluster ${count(c.id + 1)}`}
                      </button>
                    </th>
                    <td>{count(c.size)}</td>
                    <td>{ratio(c.mean_rho)}</td>
                    <td className={styles.note}>
                      {c.sectors
                        .slice(0, 3)
                        .map((x) => `${x.sector} ${count(x.count)}`)
                        .join(', ')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 className={styles.subhead}>Correlation breaks</h3>
          <VirtualTable
            label="Correlation breaks"
            className={`${styles.matrixFrame ?? ''} ${styles.virtual ?? ''} ${styles.picking ?? ''}`}
            tableClassName={styles.table}
            count={rows.length}
            head={
              <tr>
                <th scope="col">Stock</th>
                <th scope="col">Sector</th>
                <th scope="col">ETF</th>
                <th scope="col">ρ</th>
                <th scope="col">Range from</th>
                <th scope="col">p</th>
                <th scope="col">q</th>
                <th scope="col">State</th>
              </tr>
            }
            row={(i) => {
              const x = rows[i];
              if (x === undefined) return null;
              return (
                <tr
                  key={x.symbol}
                  data-state={x.state}
                  data-selected={x.symbol === symbol || undefined}
                  onClick={() => {
                    setPicked(x.symbol);
                  }}
                >
                  <th scope="row" title={x.name}>
                    {x.symbol}
                  </th>
                  <td>
                    <SectorDot sector={x.sector} />
                    {x.sector ?? '—'}
                  </td>
                  <td>{x.etf}</td>
                  <td>{ratio(x.rho)}</td>
                  <td>{ratio(x.lower)}</td>
                  <td data-digits>{format(x.p, 'stat')}</td>
                  <td data-digits>{format(x.q, 'stat')}</td>
                  <td>{STATE[x.state]}</td>
                </tr>
              );
            }}
          />

          {symbol !== null && (
            <>
              <h3 className={styles.subhead}>{symbol}</h3>
              {series.isError && (
                <p className={styles.error} role="alert">
                  {errorText(series.error)}
                </p>
              )}
              {s !== undefined && (
                <LineChart
                  time={s.time}
                  lines={[
                    { name: `ρ with ${s.etf}`, values: s.rho },
                    { name: 'Range from', values: s.lower },
                  ]}
                  level={0}
                  domain={[-1, 1]}
                  title={`${symbol} correlation with ${s.etf}`}
                  label={`${symbol}'s rolling correlation with ${s.etf} and its range's lower bound over the last year`}
                  readout={(i) =>
                    datesIn(
                      `${s.time[i] ?? ''}: ρ ${ratio(s.rho[i])}, range from ${ratio(s.lower[i])}`,
                    )
                  }
                />
              )}
              <FactorExposureCard query={factors} title={`${symbol}'s factor exposure`} />
            </>
          )}
        </>
      )}
    </div>
  );
}
