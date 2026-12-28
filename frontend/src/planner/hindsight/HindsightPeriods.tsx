import { useState, type ReactNode } from 'react';

import {
  hindsightPeriod,
  hindsightPeriods,
  type HindsightAction,
  type HindsightCell,
  type HindsightPeriod,
  type HindsightPeriods as Periods,
  type HindsightSide,
} from '../../api/hindsight.ts';
import { Button } from '../../components/Button.tsx';
import { datesIn, formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import { keepForm, movedDeposits, useHindsightStore } from '../../store/hindsightStore.ts';
import { PlannerError } from '../PlannerError.tsx';
import { percent, plainPercent, shekels } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerLinesChart } from '../PlannerLinesChart.tsx';
import { PlannerProgress } from '../PlannerProgress.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import { undoable } from '../scenarioState.ts';
import styles from '../Planner.module.css';
import own from './Hindsight.module.css';
import { Timing } from './HindsightCompare.tsx';
import { every } from './hindsightCompared.ts';
import { HindsightComparison } from './HindsightComparison.tsx';
import { HindsightGain } from './HindsightGain.tsx';
import { HindsightNames } from './HindsightName.tsx';
import {
  mapRows,
  PERIOD_FIELDS,
  periodRow,
  spread,
  strength,
  timesEven,
  timesText,
  type Paint,
  type Spread,
} from './hindsightPeriod.ts';
import { MEASURES, what, type Measure } from './hindsightRows.ts';
import { untilItsEnd, useAnswer, type HindsightRun } from './useAnswer.ts';

const MAP = 'Other periods: a map';
const STARTS = 'Every start in history';

/** The run's plan over other periods (MX6, ADR 0285). */
export function HindsightPeriods({ run }: { run: HindsightRun | null }) {
  const heading = (title: string, csv: string) => (got: Periods) => (
    <PlannerHeading csv={csv} rows={got.periods.map(periodRow)} fields={PERIOD_FIELDS}>
      {title}
    </PlannerHeading>
  );
  // Here and not in the map: it stops a period on its way when a new run takes the map away.
  const [picked, setPicked] = useState<{ run: HindsightRun; period: HindsightPeriod } | null>(null);
  const period = picked?.run === run ? picked.period : null;
  const cell = useAnswer<HindsightCell, HindsightPeriod | null>(
    'period',
    'Hindsight: one period',
    period,
  );
  return (
    <>
      <HindsightComparison
        run={run}
        id="map"
        title={MAP}
        about="The same plan started in other years and run for other lengths: its deposits move with the start and are cut at the end, in the same shekels."
        button="Draw the map"
        ask={(request, watch) => hindsightPeriods(request, 'map', watch)}
        heading={heading(MAP, 'hindsight map')}
      >
        {(got) =>
          run !== null && (
            <PeriodMap
              got={got}
              picked={period}
              onPick={(next) => {
                setPicked({ run, period: next });
                cell.start(next, (watch) => hindsightPeriod(untilItsEnd(run), next, watch));
              }}
            >
              {period !== null && <Picked period={period} cell={cell} run={run} />}
            </PeriodMap>
          )
        }
      </HindsightComparison>
      <HindsightComparison
        run={run}
        id="starts"
        title={STARTS}
        about="The same plan at its own length, started in every month there are prices for (every few months when they are many)."
        button="Run every start"
        ask={(request, watch) => hindsightPeriods(request, 'starts', watch)}
        heading={heading(STARTS, 'hindsight starts')}
      >
        {(got) => <Starts got={got} />}
      </HindsightComparison>
    </>
  );
}

const PAINTS: readonly (readonly [Paint, string])[] = [
  ['gap', 'Times an equal split'],
  ['real', 'Yearly return, real'],
];
const UP = [styles.win1, styles.win2, styles.win3, styles.win4];
const DOWN = [styles.lose1, styles.lose2, styles.lose3, styles.lose4];

const tint = (period: HindsightPeriod, paint: Paint) => {
  const found = strength(period, paint);
  return found === null ? '' : ((found.up ? UP : DOWN)[found.step] ?? '');
};

const yearsText = (years: number) => (years === 1 ? '1 year' : `${format(years, 'count')} years`);

function PeriodMap({
  got,
  picked,
  onPick,
  children,
}: {
  got: Periods;
  picked: HindsightPeriod | null;
  onPick: (period: HindsightPeriod) => void;
  /** The period picked, under the map. */
  children: ReactNode;
}) {
  const [paint, setPaint] = useState<Paint>('gap');
  const why = (shift: number, years: number | undefined) =>
    got.left_out.find((x) => x.shift === shift && x.years === years)?.why ?? 'No prices for it';
  const { years, rows } = mapRows(got.periods);
  const fewer = got.periods.some((p) => p.trading < got.stocks);
  return (
    <>
      <div className={own.filters}>
        <PlannerSelect label="Paint by" value={paint} options={PAINTS} onChange={setPaint} />
      </div>
      <div className={styles.tableFrame} tabIndex={0} role="region" aria-label="Starts by lengths">
        <table className={[styles.map, own.map].join(' ')} aria-label={MAP}>
          <thead>
            <tr>
              <th scope="col">Start</th>
              {years.map((y) => (
                <th key={y} scope="col">
                  {yearsText(y)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.shift}>
                <th scope="row" data-own={row.shift === 0 || undefined}>
                  {formatDay(row.start)}
                  {row.shift === 0 && ' (yours)'}
                </th>
                {row.cells.map((period, k) =>
                  period === undefined ? (
                    <td
                      key={years[k]}
                      className={styles.empty}
                      title={datesIn(why(row.shift, years[k]))}
                    >
                      —
                    </td>
                  ) : (
                    <td key={years[k]} className={tint(period, paint)}>
                      <button
                        type="button"
                        className={own.cell}
                        aria-pressed={picked === period}
                        aria-label={`From ${formatDay(period.start)}, ${yearsText(period.years ?? 0)}`}
                        title={`${shekels(period.route.final)}; an equal split ${shekels(period.even.final)}, ${percent(period.even.yearly_real)} a year real`}
                        onClick={() => {
                          onPick(period);
                        }}
                      >
                        <b>
                          {timesText(timesEven(period))}
                          {period.trading < got.stocks && '*'}
                        </b>
                        <span>{percent(period.route.yearly_real)}</span>
                      </button>
                    </td>
                  ),
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        Each cell: how many times an equal split the best route left, and its yearly return after
        costs, tax and the CPI. Green is more than an equal split (or than nothing), red is less.
        Click a cell to look into its period. The periods overlap, so cells beside each other are
        much the same days.
        {fewer &&
          ` * Not all of the ${format(got.stocks, 'count')} stocks traded on its first day: there was less to choose from.`}{' '}
        The stocks were picked today, knowing how they did: an equal split of them does well too.
      </p>
      {children}
    </>
  );
}

/** One period of the map, in short, and its dates for the form. */
function Picked({
  period,
  cell,
  run,
}: {
  period: HindsightPeriod;
  cell: ReturnType<typeof useAnswer<HindsightCell, HindsightPeriod | null>>;
  run: HindsightRun;
}) {
  return (
    <section aria-label="One period" className={own.period}>
      <h3 className={styles.heading}>
        From {formatDay(period.start)} to {formatDay(period.end)}
      </h3>
      {cell.running && (
        <PlannerProgress
          label="One period"
          progress={cell.job.progress}
          onCancel={cell.job.cancel}
        />
      )}
      {cell.problem !== null && <PlannerError problem={cell.problem} />}
      {cell.got !== null && <One cell={cell.got} />}
      <Button
        onClick={() => {
          undoable(
            'The form has this period’s dates: press Run for all of it.',
            () => {
              useHindsightStore
                .getState()
                .update(movedDeposits(run.form, period.shift, period.end));
            },
            keepForm,
          );
        }}
      >
        Use these dates
      </Button>
    </section>
  );
}

const DONE: PlannerColumn<HindsightAction>[] = [
  ['Date', (a) => formatDay(a.date)],
  ['What', what, (rows) => `${format(rows.length, 'count')} rows`],
  ['Stock', (a) => <HindsightNames names={a.symbols} />],
  ['Amount', (a) => shekels(a.amount)],
  ['Net profit', (a) => (a.profit == null ? '' : <HindsightGain value={a.profit} />)],
];
/** The final sum, the profit, the times and the two yearly returns. */
const FIRST = MEASURES.slice(0, 5);

/** A period in short: its numbers, when to deposit, and what was bought and sold. */
function One({ cell }: { cell: HindsightCell }) {
  const side = (name: string, of: HindsightSide): PlannerColumn<Measure> => [
    name,
    (m) => m.text(of),
  ];
  const done = cell.actions.filter((a) => a.kind === 'buy' || a.kind === 'sell');
  return (
    <>
      <PlannerTable
        label="The numbers of this period"
        columns={[
          ['Measure', (m) => <span title={m.note}>{m.label}</span>],
          side('Best route', cell.route),
          side('Equal split', cell.even),
          ...(cell.index === null ? [] : [side('S&P 500', cell.index)]),
        ]}
        rows={FIRST}
      />
      <h4 className={styles.heading}>When to deposit in it</h4>
      <Timing rows={cell.timing} />
      <h4 className={styles.heading}>What was bought and sold in it</h4>
      <PlannerTable
        label="What was bought and sold in this period"
        columns={DONE}
        rows={done}
        scroll
        dayOf={(a) => a.date}
      />
    </>
  );
}

const SPREAD: PlannerColumn<Spread>[] = [
  ['Over the starts', (r) => r.name],
  ['Worst', (r) => r.worst],
  ['Middle', (r) => r.middle],
  ['Best', (r) => r.best],
  ['Your start', (r) => r.own],
  ['Starts under yours', (r) => (r.below === null ? '—' : plainPercent(r.below))],
];

function Starts({ got }: { got: Periods }) {
  const { periods, separate, step, left_out } = got;
  const line = (name: string, of: (p: HindsightPeriod) => number | null) => ({
    name,
    path: periods.flatMap((p) => {
      const value = of(p);
      return value === null ? [] : [{ date: p.start, value }];
    }),
  });
  return (
    <>
      <PlannerLinesChart
        title="The yearly return, real, by the day the plan starts"
        lines={[
          line('Best route', (p) => p.route.yearly_real),
          line('Equal split', (p) => p.even.yearly_real),
        ]}
        show={percent}
      />
      <PlannerTable label={STARTS} columns={SPREAD} rows={spread(periods)} />
      <p className={styles.note}>
        {format(periods.length, 'count')} starts, {every(String(step)).toLowerCase()}, which hold
        only about <strong>{format(separate, 'number')} separate periods</strong>: two starts beside
        each other are nearly the same days. So the spread says how much the start mattered in this
        history, and little about the next years.
        {left_out.length > 0 &&
          ` ${format(left_out.length, 'count')} more could not run: ${datesIn(left_out[0]?.why ?? '')}.`}
      </p>
    </>
  );
}
