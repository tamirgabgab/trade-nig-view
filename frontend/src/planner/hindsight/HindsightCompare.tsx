import { useEffect, useRef, useState, type ReactNode } from 'react';

import {
  compareHindsight,
  type HindsightOf,
  type HindsightRequest,
  type HindsightResult,
  type HindsightRow,
} from '../../api/hindsight.ts';
import { isStopped } from '../../api/jobs.ts';
import { Button } from '../../components/Button.tsx';
import styles from '../Planner.module.css';
import { PlannerError } from '../PlannerError.tsx';
import { percent, shekels, signedShekels } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { problemOf, type PlannerProblem } from '../plannerProblem.tsx';
import { PlannerProgress } from '../PlannerProgress.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import { useJob } from '../useJob.ts';
import { WaterfallChart } from '../WaterfallChart.tsx';
import own from './Hindsight.module.css';
import { HindsightGain } from './HindsightGain.tsx';
import {
  COMPARE_FIELDS,
  compareRow,
  costs,
  every,
  ladderRows,
  monthOf,
  monthRows,
  often,
  rungs,
  type Cost,
  type Often,
  type Rung,
} from './hindsightCompared.ts';

/** A run on screen: what it was asked and its answer. */
export interface HindsightRun {
  request: HindsightRequest;
  result: HindsightResult;
}

const WHAT: readonly {
  of: HindsightOf;
  title: string;
  about: string;
  button: string;
  Rows: (props: { rows: HindsightRow[]; result: HindsightResult }) => ReactNode;
}[] = [
  {
    of: 'ladder',
    title: 'What knowing the future was worth',
    about:
      'One thing known in advance is added at a time, on the same deposits, costs and tax: which one stock was best, which was best for each deposit, and when to switch.',
    button: 'Show the ladder',
    Rows: Ladder,
  },
  {
    of: 'often',
    title: 'How often to decide, and in which month',
    about:
      'The same plan with its decisions every 2 years, year, half year, quarter and month, from every month of the calendar.',
    button: 'Compare the rhythms',
    Rows: Rhythms,
  },
  {
    of: 'costs',
    title: 'What each input costs',
    about: 'The best route is searched again without each cost and each limit your plan has.',
    button: 'Show what each input costs',
    Rows: Costs,
  },
  {
    of: 'schedules',
    title: 'The same sum, put in another way',
    about:
      'Everything your plan puts in, at once on its first day or split evenly from that day until the end.',
    button: 'Compare the ways to deposit',
    Rows: Ways,
  },
];

/** The run's plan with one thing changed at a time (MX5, ADR 0284), each comparison on its own
 *  click: some search it dozens of times. */
export function HindsightCompare({ run }: { run: HindsightRun | null }) {
  return WHAT.map((what) => <Comparison key={what.of} run={run} {...what} />);
}

function Comparison({
  run,
  of,
  title,
  about,
  button,
  Rows,
}: { run: HindsightRun | null } & (typeof WHAT)[number]) {
  const [got, setGot] = useState<{ run: HindsightRun; rows: HindsightRow[] } | null>(null);
  const [failed, setFailed] = useState<{ run: HindsightRun; problem: PlannerProblem } | null>(null);
  const [running, setRunning] = useState(false);
  const job = useJob(`planner:hindsight-${of}`, `Hindsight: ${title}`, 'hindsight');
  // What was asked of a run that is no longer on screen is stopped.
  const asked = useRef<{ run: HindsightRun; stop: () => void } | null>(null);
  useEffect(() => {
    if (asked.current !== null && asked.current.run !== run) asked.current.stop();
  }, [run]);
  if (run === null) return null;
  const rows = got?.run === run ? got.rows : null;

  const start = () => {
    setRunning(true);
    setFailed(null);
    asked.current = { run, stop: job.cancel };
    // Until the run's own last day: a newer price would compare two plans.
    compareHindsight({ ...run.request, end: run.result.end }, of, job.watch())
      .then((found) => {
        setGot({ run, rows: found });
        job.finish(true);
      })
      .catch((cause: unknown) => {
        job.finish(false);
        if (!isStopped(cause)) setFailed({ run, problem: problemOf(cause) });
      })
      .finally(() => {
        asked.current = null;
        setRunning(false);
      });
  };
  return (
    <section aria-label={title}>
      {rows === null ? (
        <h2 className={styles.heading}>{title}</h2>
      ) : (
        <PlannerHeading csv={`hindsight ${of}`} rows={rows.map(compareRow)} fields={COMPARE_FIELDS}>
          {title}
        </PlannerHeading>
      )}
      <p className={[styles.note, own.about].join(' ')}>{about}</p>
      {running ? (
        <PlannerProgress label={title} progress={job.progress} onCancel={job.cancel} />
      ) : (
        rows === null && <Button onClick={start}>{button}</Button>
      )}
      {failed?.run === run && <PlannerError problem={failed.problem} />}
      {rows !== null && <Rows rows={rows} result={run.result} />}
    </section>
  );
}

const RUNGS: PlannerColumn<Rung>[] = [
  ['What is known', (r) => r.name],
  ['Final sum, net', (r) => shekels(r.side.final)],
  ['It added', (r) => (r.added === null ? '' : <HindsightGain value={r.added} />)],
  ['Yearly return, net', (r) => percent(r.side.yearly)],
];

function Ladder({ rows, result }: { rows: HindsightRow[]; result: HindsightResult }) {
  const ladder = rungs(rows, result);
  return (
    <>
      <WaterfallChart
        rows={ladderRows(ladder)}
        names={['Final sum']}
        title="What knowing the future was worth"
        label="From an equal split to everything known in advance"
        money={shekels}
        signedMoney={signedShekels}
        written
      />
      <PlannerTable label="What knowing the future was worth" columns={RUNGS} rows={ladder} />
      <p className={styles.note}>
        Every rung buys on each deposit’s own day and has no limits. Your plan and the S&P 500 stand
        beside the ladder and are no rungs of it: your plan has its limits and waits for its
        decisions, so it can end under a rung or above it.
        {(ladder[1]?.added ?? 0) < 0 &&
          ' Here no one stock beat the equal split: one stock for all the money cannot start with one stock and go on with another that joins later.'}
      </p>
    </>
  );
}

function Rhythms({ rows, result }: { rows: HindsightRow[]; result: HindsightResult }) {
  const found = often(rows);
  const [picked, setPicked] = useState('12');
  const months = found.some((r) => r.months.length > 1);
  const chosen = found.find((r) => r.key === picked) ?? found[0];
  const columns: PlannerColumn<Often>[] = [
    ['One decides', (r) => every(r.key)],
    ...(months
      ? ([
          ['Best month', (r) => (r.months.length > 1 ? monthOf(r.best) : 'All')],
          ['It leaves', (r) => shekels(r.best.side.final)],
          ['The middle month', (r) => shekels(r.middle)],
          ['Worst month', (r) => (r.months.length > 1 ? monthOf(r.worst) : 'All')],
          ['The worst leaves', (r) => shekels(r.worst.side.final)],
        ] satisfies PlannerColumn<Often>[])
      : ([['Final sum, net', (r) => shekels(r.best.side.final)]] satisfies PlannerColumn<Often>[])),
    ['Yearly return, net', (r) => percent(r.best.side.yearly)],
    ['With nothing ever sold', (r) => shekels(r.held)],
  ];
  return (
    <>
      <PlannerTable label="How often to decide" columns={columns} rows={found} />
      <p className={styles.note}>
        Under your plan’s limits, which leaves {shekels(result.route.final)}.{' '}
        {months
          ? 'The best month was known only afterwards; how far it is from the worst is what the choice of a month was worth. The yearly return and the last column are of each rhythm’s best month.'
          : 'This plan’s search is long, or it has no calendar, so each rhythm runs once and not from every month.'}
      </p>
      {months && chosen !== undefined && (
        <>
          <div className={own.filters}>
            <PlannerSelect
              label="The months of"
              value={chosen.key}
              options={found
                .filter((r) => r.months.length > 1)
                .map((r) => [r.key, every(r.key)] as const)}
              onChange={setPicked}
            />
          </div>
          <WaterfallChart
            rows={monthRows(chosen)}
            names={['Final sum']}
            title="The final sum by the month one decides in"
            label={`The final sum by the month one decides in: ${every(chosen.key).toLowerCase()}`}
            money={shekels}
            signedMoney={signedShekels}
            written
          />
        </>
      )}
    </>
  );
}

const COSTS: PlannerColumn<Cost>[] = [
  ['Without', (r) => r.name],
  ['Final sum, net', (r) => shekels(r.side.final)],
  ['More than your plan', (r) => <HindsightGain value={r.more} />],
  ['Yearly return, net', (r) => percent(r.side.yearly)],
  ['The route', (r) => (r.changed ? 'Another one' : 'The same')],
];

function Costs({ rows, result }: { rows: HindsightRow[]; result: HindsightResult }) {
  const found = costs(rows);
  if (found.length === 0) {
    return <p className={styles.note}>Your plan has no cost, tax, limit or dollar to leave out.</p>;
  }
  return (
    <>
      <PlannerTable label="What each input costs" columns={COSTS} rows={found} />
      <p className={styles.note}>
        Your plan leaves {shekels(result.route.final)}. The differences do not add up: without one
        input the best route may be another one, and each is left out alone.
      </p>
    </>
  );
}

const WAYS: PlannerColumn<Pick<Rung, 'name' | 'side'>>[] = [
  ['Put in', (r) => r.name],
  ['Final sum, net', (r) => shekels(r.side.final)],
  ['Net profit', (r) => <HindsightGain value={r.side.profit} />],
  ['Yearly return, net', (r) => percent(r.side.yearly)],
  ['Yearly return, net, real', (r) => percent(r.side.yearly_real)],
];

function Ways({ rows, result }: { rows: HindsightRow[]; result: HindsightResult }) {
  return (
    <>
      <PlannerTable
        label="The same sum, put in another way"
        columns={WAYS}
        rows={[
          { name: 'As your plan does', side: result.route },
          ...rows.map((r) => ({ name: every(r.key), side: r.side })),
        ]}
      />
      <p className={styles.note}>
        {shekels(result.route.deposited)} each time. Money put in early is longer in the market, so
        the profit favours it whatever was bought; the yearly return is what the money made while it
        was in, the days it waited in cash for a decision included.
      </p>
    </>
  );
}
