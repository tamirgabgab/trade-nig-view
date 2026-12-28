import { useQueryClient } from '@tanstack/react-query';
import { Fragment, useEffect, useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { isStopped, type JobProgress } from '../api/jobs.ts';
import { useSymbols } from '../api/market.ts';
import {
  runRanking,
  useRanking,
  type BoardRow,
  type FeatureTest,
  type RankingSummary,
} from '../api/ranking.ts';
import { Badge } from '../components/Badge.tsx';
import { ListOrdered } from 'lucide-react';

import { Button } from '../components/Button.tsx';
import { EmptyState } from '../components/EmptyState.tsx';
import { datesIn } from '../components/calendar.ts';
import { CsvButton } from '../components/CsvButton.tsx';
import { csvFileName } from '../components/csv.ts';
import { rankingBoard, rankingForward } from '../components/csvTables.ts';
import { computedAgo } from '../components/formatClock.ts';
import { format } from '../components/formatNumber.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { VirtualTable } from '../components/VirtualTable.tsx';
import { VerdictReasons } from '../components/VerdictReasons.tsx';
import { PlannerProgress } from '../planner/PlannerProgress.tsx';
import styles from '../research/Research.module.css';
import { spread } from './rankingSpread.ts';

const count = (n: number | null | undefined) => format(n, 'count');
const stat = (x: number | null | undefined) => format(x, 'stat');
const share = (x: number | null | undefined) => format(x, 'fraction');
const rr = (x: number | null | undefined) => format(x, 'ratio', { signed: true });
const STATUS = { kept: 'Kept', zero: 'Weight 0', left_out: 'Left out' } as const;

/**
 * The ranking across stocks (QB8, ADR 0155): each feature's rank-IC by horizon (Newey-West, the family's FDR)
 * and its quantiles net of costs over the research universe, point in time; the features that
 * pass rank the trading universe, the top candidates get DT11's calibrated odds of a plan with
 * the regime as sources that must pass, and the board keeps the best expected R under the
 * correlation limit, each with DT4's size and DT5's check. Shown only: no ticket or paper account
 * changes. Read from the stored run; Recompute runs it again (it also runs after each close).
 */
export function Ranking() {
  const board = useRanking();
  const zone = useDisplayTimeZone();
  const client = useQueryClient();
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const data = board.data;
  const r = data?.result ?? null;

  const run = () => {
    if (controller.current !== null) return;
    const next = new AbortController();
    controller.current = next;
    setRunning(true);
    setRunError(null);
    setProgress(null);
    runRanking({ signal: next.signal, onProgress: setProgress })
      .catch((cause: unknown) => {
        if (!isStopped(cause)) setRunError(errorText(cause));
      })
      .finally(() => {
        controller.current = null;
        setRunning(false);
        void client.invalidateQueries({ queryKey: ['ranking'] });
      });
  };
  // A run already going (the nightly one): followed as if Recompute was pressed (it joins it).
  const going = data?.job?.id;
  useEffect(() => {
    if (going !== undefined) run();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per run found
  }, [going]);

  return (
    <div className={styles.page}>
      {board.isError && (
        <p className={styles.error} role="alert">
          {errorText(board.error)}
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
          label="Ranking"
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
          Settings › Quant or Day trading changed since this run: Recompute to use them.
        </p>
      )}
      <p className={styles.warning} role="note">
        <strong>Shown only:</strong> candidates to study on paper, not orders. Nothing here changes
        a ticket or a paper account, and nothing is sent anywhere.
      </p>
      {board.isPending && (
        <p className={styles.note} role="status">
          Reading the stored run…
        </p>
      )}
      {!board.isPending && r === null && (
        <EmptyState
          icon={<ListOrdered size={24} />}
          action={{
            label: 'Recompute',
            onClick: run,
            blocked: running ? 'Computing now: the progress is above.' : null,
          }}
        >
          Not computed yet: it also runs by itself after each close.
        </EmptyState>
      )}
      {r !== null && <Result r={r} open={open} onOpen={setOpen} />}
    </div>
  );
}

function Result({
  r,
  open,
  onOpen,
}: {
  r: RankingSummary;
  open: string | null;
  onOpen: (symbol: string | null) => void;
}) {
  const method = r.fdr_method.toUpperCase();
  return (
    <>
      <dl className={styles.facts} aria-label="The run">
        <dt>Stocks</dt>
        <dd>
          {datesIn(
            `${count(r.stocks)} with bars; ${count(r.members)} members of the S&P 500 on ${r.as_of}`,
          )}
        </dd>
        <dt>Past members</dt>
        <dd>
          {r.past === 0
            ? '—'
            : `${count(r.missing)} of ${count(r.past)} left out (${share(r.missing / r.past)}): bars not their own, or none yet`}
        </dd>
        <dt>Test</dt>
        <dd data-digits>
          {datesIn(
            `From ${r.first_day}, horizons ${r.horizons.map((h) => count(h)).join(', ')} days; days with at least ${count(r.min_stocks)} stocks; ${method} q ≤ ${stat(r.fdr_q)}; cost ${format(r.cost_bps, 'bps')} a side`,
          )}
        </dd>
        {r.left_out.length > 0 && (
          <>
            <dt>Left out</dt>
            <dd>{r.left_out.map((l) => `${count(l.count)}, ${l.reason}`).join('; ')}</dd>
          </>
        )}
      </dl>
      <p className={styles.note}>
        {r.survivorship}. <LearnLink target="cross-sectional-ranking">How it is computed</LearnLink>
      </p>

      <h3 className={styles.subhead}>The gate: the composite, its direction set in advance</h3>
      <Tests
        label="Composite tests"
        r={r}
        tests={r.composite}
        name={() => 'Composite'}
        sign={() => 1}
      />
      <p className={styles.note}>
        {`One-sided p: the four features' signed z-scores averaged, each sign set before the data; ${method} over its own ${count(r.composite.length)} horizons.`}
      </p>
      <h3 className={styles.subhead}>Each feature alone (information)</h3>
      <Tests
        label="Feature tests"
        r={r}
        tests={r.tests}
        name={(id) => r.features.find((f) => f.id === id)?.name ?? id}
        sign={(id) => r.features.find((f) => f.id === id)?.sign ?? 1}
      />
      {/* A feature's q is a statistic (3 digits). */}
      <ul className={styles.note} aria-label="Features used" data-digits>
        {r.features.map((f) => (
          <li key={f.id}>
            {`${f.name}: ${f.sign > 0 ? 'higher' : 'lower'} ranks higher (set in advance); ${f.why}`}
          </li>
        ))}
      </ul>

      <h3 className={styles.subhead}>The regime as sources</h3>
      <ul className={styles.note} aria-label="Regime sources">
        {r.regime.map((g) => (
          <li key={g.id}>
            {g.scored === 0
              ? `${g.name}: no candidate`
              : `${g.name}: kept by ${count(g.kept)} of ${count(g.scored)} candidates (weight 0 elsewhere: Details say why)`}
          </li>
        ))}
      </ul>

      <h3 className={styles.subhead}>
        {`The board: ${count(r.horizon)} days, of ${count(r.candidates)} candidates ranked`}
      </h3>
      {!r.gate && (
        <p className={styles.warning} role="note">
          The composite did not pass the test, so nothing ranks the stocks: the board stays empty.
        </p>
      )}
      {r.board_note !== null && <p className={styles.note}>{r.board_note}.</p>}
      {r.board.length > 0 && (
        <>
          <p className={styles.note}>
            The plan&apos;s odds enter at the as-of close; the IC tests and the forward record at
            the next close.
          </p>
          <CsvButton
            size="sm"
            name="ranking board"
            table={() => rankingBoard(r.board)}
            file={() => csvFileName(['ranking', 'board', r.as_of])}
          />
          <Board rows={r.board} open={open} onOpen={onOpen} />
        </>
      )}
      {r.skipped.length > 0 && (
        <p className={styles.note}>
          {`Not on the board: ${r.skipped.map((s) => `${s.symbol} (${s.why})`).join('; ')}.`}
        </p>
      )}

      <h3 className={styles.subhead}>The forward record</h3>
      {r.forward.length === 0 ? (
        <p className={styles.note}>No stored board has reached its horizon yet.</p>
      ) : (
        <>
          <CsvButton
            size="sm"
            name="forward record"
            table={() => rankingForward(r)}
            file={() => csvFileName(['ranking', 'forward-record'])}
          />
          {/* One row a night, with no cap: drawn in view only (performance rule 6, QB9's review). */}
          <VirtualTable
            label="Forward record"
            className={styles.virtual}
            tableClassName={styles.table}
            height={280}
            count={r.forward.length}
            head={
              <tr>
                <th scope="col">Board of</th>
                <th scope="col">Days</th>
                <th scope="col">Candidates</th>
                <th scope="col">Their return, net</th>
                <th scope="col">Trading stocks, gross</th>
              </tr>
            }
            row={(i) => {
              const f = r.forward[i];
              return f === undefined ? null : (
                <tr key={f.as_of}>
                  <th scope="row">{datesIn(f.as_of)}</th>
                  <td>{count(f.h)}</td>
                  <td>{count(f.stocks)}</td>
                  <td>{share(f.board)}</td>
                  <td>{share(f.universe)}</td>
                </tr>
              );
            }}
          />
        </>
      )}
    </>
  );
}

/** Why some of the tests did not run (the backend's `feature_why`), in one line. */
function untested(missing: readonly FeatureTest[], of: number, r: RankingSummary): string {
  const which =
    missing.length === of ? 'Not tested' : `${count(missing.length)} of ${count(of)} not tested`;
  const empty = missing.some((t) => t.ic === null || t.days === 0);
  const short = missing.some((t) => t.ic !== null && t.days > 0);
  return `${which}: ${[
    ...(empty
      ? [`a day needs ${count(r.min_stocks)} stocks, and ${count(r.stocks)} have bars`]
      : []),
    ...(short ? ['too few days, or no spread between them'] : []),
  ].join('; ')}.`;
}

function Tests({
  label,
  r,
  tests,
  name,
  sign,
}: {
  label: string;
  r: RankingSummary;
  tests: FeatureTest[];
  name: (id: string) => string;
  sign: (id: string) => number;
}) {
  const run = tests.filter((t) => t.p !== null);
  const missing = tests.filter((t) => t.p === null);
  return (
    <>
      {run.length > 0 && (
        <table className={styles.table} aria-label={label}>
          <thead>
            <tr>
              <th scope="col">Test</th>
              <th scope="col">Days ahead</th>
              <th scope="col">Rank-IC</th>
              <th scope="col">NW t</th>
              <th scope="col">p</th>
              <th scope="col">q</th>
              <th scope="col">Days</th>
              <th scope="col">Stocks a day</th>
              <th scope="col">Spread, gross</th>
              <th scope="col">Spread, net</th>
              <th scope="col">Sharpe</th>
              <th scope="col">Verdict</th>
            </tr>
          </thead>
          <tbody>
            {run.map((t) => {
              const [gross, net] = spread(t, sign(t.feature));
              return (
                <tr key={`${t.feature}-${String(t.h)}`}>
                  <th scope="row">{name(t.feature)}</th>
                  <td>{count(t.h)}</td>
                  <td data-digits>{stat(t.ic)}</td>
                  <td>{format(t.t, 'ratio')}</td>
                  <td data-digits>{stat(t.p)}</td>
                  <td data-digits>{stat(t.q)}</td>
                  <td>{count(t.days)}</td>
                  <td>{count(t.stocks)}</td>
                  <td>{share(gross)}</td>
                  <td>{share(net)}</td>
                  <td>{format(t.sharpe, 'ratio')}</td>
                  <td>{t.passed ? 'Passes' : 'Fails'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {missing.length > 0 && <p className={styles.note}>{untested(missing, tests.length, r)}</p>}
    </>
  );
}

function Board({
  rows,
  open,
  onOpen,
}: {
  rows: BoardRow[];
  open: string | null;
  onOpen: (symbol: string | null) => void;
}) {
  const symbols = useSymbols().data;
  const price = (x: number, symbol: string) =>
    format(x, 'price', { decimals: symbols?.find((s) => s.symbol === symbol)?.decimals ?? 2 });
  return (
    <table className={styles.table} aria-label="Ranking board">
      <thead>
        <tr>
          <th scope="col">Candidate</th>
          <th scope="col">Rank</th>
          <th scope="col">Entry</th>
          <th scope="col">Stop</th>
          <th scope="col">Target</th>
          <th scope="col">P(target first)</th>
          <th scope="col">E[R] net</th>
          <th scope="col">Size</th>
          <th scope="col">My limits</th>
          <th scope="col">Why</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((b) => (
          <Fragment key={b.symbol}>
            <tr>
              <th scope="row" title={b.name}>
                {b.symbol}
              </th>
              <td>{count(b.rank)}</td>
              <td>{price(b.entry, b.symbol)}</td>
              <td>{price(b.stop, b.symbol)}</td>
              <td>{price(b.target, b.symbol)}</td>
              <td>{`${share(b.p)} [${share(b.p_low)}, ${share(b.p_high)}]`}</td>
              <td>{`${rr(b.e_r)} [${rr(b.e_r_low)}, ${rr(b.e_r_high)}]`}</td>
              <td>{format(b.units, 'quantity')}</td>
              <td>
                <Badge tone={b.check.passed ? 'up' : 'down'}>
                  {b.check.passed ? 'PASS' : 'BLOCK'}
                </Badge>
              </td>
              <td>
                <Button
                  size="sm"
                  aria-expanded={open === b.symbol}
                  aria-label={`Details of ${b.symbol}`}
                  onClick={() => {
                    onOpen(open === b.symbol ? null : b.symbol);
                  }}
                >
                  {open === b.symbol ? 'Hide' : 'Details'}
                </Button>
              </td>
            </tr>
            {open === b.symbol && (
              <tr>
                <td colSpan={10} className={styles.note}>
                  <p>
                    {`${b.name}. ${b.beats_constant === true ? 'Beats' : b.beats_constant === false ? 'Does not beat' : 'Not yet shown to beat'} the base rate out of sample, over the later ${count(b.labelled)} past plays; ${share(b.neither)} hit neither side; costs ${rr(b.cost_r)} R.`}
                    {b.why !== null && ` ${b.why}.`}
                  </p>
                  <VerdictReasons verdict={b.check} />
                  <ul aria-label={`Sources of ${b.symbol}`}>
                    {b.sources.map((s) => (
                      <li key={s.id}>
                        {`${s.name}: ${STATUS[s.status]}${s.why !== null ? `, ${s.why}` : ''}`}
                      </li>
                    ))}
                  </ul>
                </td>
              </tr>
            )}
          </Fragment>
        ))}
      </tbody>
    </table>
  );
}
