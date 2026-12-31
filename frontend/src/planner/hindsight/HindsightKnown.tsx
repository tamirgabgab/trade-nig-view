import { useMemo } from 'react';

import { hindsightKnown, type HindsightKnown as Known } from '../../api/hindsight.ts';
import { datesIn, formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { useHindsightStore } from '../../store/hindsightStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { percent, plainPercent, shekels } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import own from './Hindsight.module.css';
import { HindsightComparison } from './HindsightComparison.tsx';
import {
  luckRows,
  luckText,
  PAIR_FIELDS,
  pairRow,
  PICK_FIELDS,
  WAY_FIELDS,
  wayFile,
  wayRows,
  type Luck,
  type WayRow,
} from './hindsightLuck.ts';
import { HindsightNames } from './HindsightName.tsx';
import { HindsightRoutes } from './HindsightRoutes.tsx';
import { CASH } from './hindsightGraph.ts';
import type { HindsightRun } from './hindsightRun.ts';

const TITLE = 'Could it have been known';

/** What the run's days would have left somebody who did not know the future (MX7, ADR 0286). */
export function HindsightKnown({ run }: { run: HindsightRun | null }) {
  const { months, cash } = useHindsightStore((s) => s.form.known);
  const update = useHindsightStore((s) => s.update);
  // Another look-back is another question: its answer is asked for again.
  const asked = useMemo(
    () => (run === null ? null : { ...run, known: { months, cash } }),
    [run, months, cash],
  );
  return (
    <HindsightComparison
      run={asked}
      id="known"
      title={TITLE}
      about="How much of the most was there for somebody who knew nothing: the stock that did best in the last months, the one that did worst, an equal split and the S&P 500, among routes picked at random."
      button="Run the ways that know nothing"
      fields={
        <div className={own.filters}>
          <PlannerField
            label="Look back, months"
            kind="count"
            value={months}
            min={1}
            max={60}
            onChange={(value) => {
              update({ known: { months: value, cash } });
            }}
          />
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={cash}
              onChange={(event) => {
                update({ known: { months, cash: event.target.checked } });
              }}
            />
            Money may wait in cash
          </label>
        </div>
      }
      ask={(request, watch) => hindsightKnown(request, { months, cash }, watch)}
      heading={(got) => (
        <PlannerHeading csv="hindsight known" rows={wayRows(got).map(wayFile)} fields={WAY_FIELDS}>
          {TITLE}
        </PlannerHeading>
      )}
    >
      {(got) => <Answer got={got} months={months} cash={cash} />}
    </HindsightComparison>
  );
}

const WAYS: PlannerColumn<WayRow>[] = [
  ['The way', (w) => w.name],
  ['Final sum, net', (w) => shekels(w.left.final)],
  ['Of the most', (w) => plainPercent(w.ofCeiling)],
  ['Yearly return, net, real', (w) => percent(w.left.yearly_real)],
  ['Left more than', (w) => (w.beats === null ? '' : `${plainPercent(w.beats)} of the routes`)],
];

const bought = (symbol: string | null) => <HindsightNames names={[symbol ?? CASH]} />;

/** Why both rules hold cash. */
const why = (early: boolean) => (early ? 'No prices so far back' : 'No stock rose');

const PICKS: PlannerColumn<Known['picks'][number]>[] = [
  ['Decided on', (p) => formatDay(p.date), (rows) => `${format(rows.length, 'count')} decisions`],
  ['The last winner', (p) => bought(p.winner)],
  ['It had made', (p) => (p.winner === null ? why(p.early) : percent(p.winner_change))],
  ['The last loser', (p) => bought(p.loser)],
  ['It had lost or made', (p) => (p.loser === null ? '' : percent(p.loser_change))],
];

const LUCK: PlannerColumn<Luck>[] = [
  ['Of one period', (r) => r.name],
  ['First in the next', (r) => r.firsts],
  ['By chance', (r) => r.expected],
  ['So often or more, by chance', (r) => r.chance],
  ['Did better than', (r) => `${r.better} of the others`],
  ['As good or better, by chance', (r) => r.betterChance],
];

type PairRow = NonNullable<Known['repeat']>['pairs'][number];
const PAIRS: PlannerColumn<PairRow>[] = [
  ['Until', (p) => formatDay(p.middle), (rows) => `${format(rows.length, 'count')} pairs`],
  ['Its winner', (p) => bought(p.winner.symbol)],
  ['Made', (p) => percent(p.winner.before)],
  ['In the next', (p) => `${format(p.winner.place, 'count')} of ${format(p.stocks, 'count')}`],
  ['Its loser', (p) => bought(p.loser.symbol)],
  ['Lost or made', (p) => percent(p.loser.before)],
  ['Then', (p) => `${format(p.loser.place, 'count')} of ${format(p.stocks, 'count')}`],
];

function Answer({ got, months, cash }: { got: Known; months: number; cash: boolean }) {
  const { routes, picks, repeat, warnings } = got;
  const ways = wayRows(got);
  const early = picks.filter((p) => p.early).length;
  const span = `${format(months, 'count')} ${months === 1 ? 'month' : 'months'}`;
  const [low, , middle, , high] = routes.quantiles;
  return (
    <>
      <PlannerTable label={TITLE} columns={WAYS} rows={ways} />
      <p className={styles.note}>
        All of them buy on each deposit’s own day, with your costs, tax and calendar and no limits.
        On each decision the last winner is the stock that made the most in the {span} until the day
        before, and the last loser the one that made the least; neither sees the price it buys at.
        {cash && ' When no stock rose, both wait in cash.'}
        {early > 0 &&
          ` On ${format(early, 'count')} of the ${format(picks.length, 'count')} decisions no stock had prices so far back, and the money waited.`}{' '}
        The stocks themselves were picked today, knowing how they did, so all of these are better
        than they would have been.
        {warnings.length > 0 && ` ${datesIn(warnings.join('. '))}.`}
      </p>
      <HindsightRoutes routes={routes} ways={ways} />
      <p className={styles.note}>
        {routes.every
          ? `All ${format(routes.count, 'count')} routes there are`
          : `${format(routes.count, 'count')} routes picked at random`}
        , a stock{cash ? ' or cash' : ''} on each decision. The middle one left {shekels(middle)},
        and nine of ten between {shekels(low)} and {shekels(high)}. Each sale in them is taxed by
        itself, with parts of a share and no flat fee. On the graph and in the last column each way
        is measured so too, so its line may stand a little off its final sum.
      </p>
      <PlannerHeading csv="hindsight rules" rows={picks} fields={PICK_FIELDS}>
        What the two rules bought
      </PlannerHeading>
      <PlannerTable
        label="What the two rules bought"
        columns={PICKS}
        rows={picks}
        scroll
        dayOf={(p) => p.date}
      />
      {repeat === null ? (
        <p className={styles.note}>
          No two periods of {span} have prices of two stocks: nothing says whether a winner goes on
          winning.
        </p>
      ) : (
        <>
          <PlannerHeading
            csv="hindsight repeats"
            rows={repeat.pairs.map(pairRow)}
            fields={PAIR_FIELDS}
          >
            Does a winner go on winning
          </PlannerHeading>
          <PlannerTable
            label="Does a winner go on winning"
            columns={LUCK}
            rows={luckRows(repeat)}
          />
          <p className={styles.note}>
            <strong>{luckText(repeat)}</strong> All the history there is, cut into periods of {span}{' '}
            that do not overlap, back from the plan’s end; what each stock made in shekels, before
            costs and tax. Chance: each place in the next period as likely as any other.
          </p>
          <PlannerTable
            label="Each period’s winner and loser in the next"
            columns={PAIRS}
            rows={repeat.pairs}
            scroll
            dayOf={(p) => p.middle}
          />
        </>
      )}
    </>
  );
}
