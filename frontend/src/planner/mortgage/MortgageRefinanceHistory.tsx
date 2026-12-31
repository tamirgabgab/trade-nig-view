import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';

import { refinanceHistory, type RefinanceHistory } from '../../api/mortgage.ts';
import { Button } from '../../components/Button.tsx';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import { hasDiscounting, toRefinance, type MortgageForm } from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { PlannerError } from '../PlannerError.tsx';
import { percent, signedShekels, span } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerHistogram } from '../PlannerHistogram.tsx';
import { problemOf } from '../plannerProblem.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerStory } from '../PlannerStory.tsx';
import { PlannerTable } from '../PlannerTable.tsx';
import { spreadOf } from './mortgageStarts.ts';
import { trackName } from './mortgageWords.ts';
import {
  byMove,
  gainsOf,
  HISTORY_FIELDS,
  historySentence,
  refinanceFile,
  sweepAt,
} from './refinanceWords.ts';

const TITLE = 'Every month in history';

/** A track of a run taken in every month the average rates are published for, and refinanced some
 *  years later (MG4, ADR 0303); asked for by its button, of the run it is under. */
export function MortgageRefinanceHistory({ form }: { form: MortgageForm }) {
  const able = form.tracks.flatMap((t, i) => (t.to.on && hasDiscounting(t) ? [i] : []));
  const [picked, setPicked] = useState<number | null>(null);
  const track = able.find((i) => i === picked) ?? able[0];
  const request = { ...toRefinance(form), track: track ?? 0 };
  const now = JSON.stringify(request);
  const [asked, setAsked] = useState<string | null>(null);
  const { data, error, isFetching, refetch } = useQuery({
    queryKey: ['planner', 'refinance-history', now],
    queryFn: () => refinanceHistory(request),
    enabled: asked === now,
    retry: false,
  });
  const got = asked === now ? data : undefined;
  const section = useRef<HTMLElement>(null);
  useEffect(() => {
    // The button that held the focus goes with the answer.
    if (got !== undefined && document.activeElement === document.body) section.current?.focus();
  }, [got]);
  return (
    <section aria-label={TITLE} ref={section} tabIndex={-1}>
      {got === undefined ? (
        <h2 className={styles.heading}>{TITLE}</h2>
      ) : (
        <PlannerHeading csv="refinancing history" rows={refinanceFile(got)} fields={HISTORY_FIELDS}>
          {TITLE}
        </PlannerHeading>
      )}
      <p className={styles.note}>
        The same track taken in every month the average rates are published for (since 2013, linked
        ones since 2011), and refinanced some years later at the average rates of that day, with
        today’s margins above or below them.
      </p>
      {track === undefined ? (
        <p className={styles.note}>
          None of the refinanced tracks has a rate fixed for more than a year, so no fee of theirs
          has discounting and there is nothing to compare over the years.
        </p>
      ) : (
        <>
          {able.length > 1 && (
            <div className={styles.grid}>
              <PlannerSelect
                label="Refinanced in history"
                text="Track"
                className={styles.wide}
                value={String(track)}
                options={able.map((i) => [String(i), trackName(form.tracks, i)] as const)}
                onChange={(value) => {
                  setPicked(Number(value));
                }}
              />
            </div>
          )}
          {got === undefined && (
            <Button
              disabled={isFetching}
              onClick={() => {
                if (asked === now) void refetch();
                else setAsked(now);
              }}
            >
              {isFetching ? 'Running…' : 'Run every month'}
            </Button>
          )}
          {asked === now && !isFetching && error !== null && (
            <PlannerError problem={problemOf(error)} />
          )}
          {got !== undefined && <Answer key={now} got={got} />}
        </>
      )}
    </section>
  );
}

function Answer({ got }: { got: RefinanceHistory }) {
  const [years, setYears] = useState<number | null>(null);
  const sweep = sweepAt(got, years);
  const groups = byMove(sweep.starts);
  const [first, last] = [sweep.starts[0], sweep.starts.at(-1)];
  const margin = (value: number) => `${format(value, 'number', { signed: true })} points`;
  const named = (n: number) => `${span(12 * n)}${n === got.years ? ' (yours)' : ''}`;
  return (
    <>
      <PlannerStory
        tab="mortgage"
        sentence={historySentence(got)}
        warnings={got.warnings}
        assumptions={got.assumptions}
      />
      <div className={styles.grid}>
        <PlannerSelect
          label="Refinanced after"
          value={String(sweep.years)}
          options={got.sweeps.map((s) => [String(s.years), named(s.years)] as const)}
          onChange={(value) => {
            setYears(Number(value));
          }}
        />
      </div>
      <PlannerHistogram
        key={sweep.years}
        samples={groups.map((g) => gainsOf(g.starts))}
        names={groups.map((g) => g.name)}
        measure="gain of refinancing"
        format={signedShekels}
        step={1000}
        over="starts"
        from={0}
      />
      <p className={styles.note}>
        {format(sweep.starts.length, 'count')} loans taken from {formatDay(first?.taken ?? '')} to{' '}
        {formatDay(last?.taken ?? '')} hold only about{' '}
        <strong>{format(sweep.separate, 'number')} separate ones</strong>: the averages are
        published only since 2013, linked ones since 2011. This is how it went, and little about the
        next years. A loan’s rate is the average of its day {margin(got.loan_margin_pct)}, and an
        offer’s {margin(got.offer_margin_pct)}.
      </p>
      <h3 className={styles.heading}>By the years until it</h3>
      <PlannerTable
        label="By the years until it"
        columns={[
          ['Refinanced after', (s) => named(s.years)],
          ['Loans', (s) => format(s.starts.length, 'count')],
          ['Separate, about', (s) => format(s.separate, 'number')],
          ['Gained', (s) => percent(spreadOf(gainsOf(s.starts))?.ahead)],
          ['A tenth are below', (s) => signedShekels(spreadOf(gainsOf(s.starts))?.low)],
          ['Half are below', (s) => signedShekels(spreadOf(gainsOf(s.starts))?.middle)],
          ['A tenth are above', (s) => signedShekels(spreadOf(gainsOf(s.starts))?.high)],
        ]}
        rows={got.sweeps}
      />
      <p className={styles.note}>
        In a fixed loan’s first three years the bank’s fee takes all of a fall of the average rate:
        an offer at the average gains only where the loan was above the average of its day for the
        time that is left. The fee of a rate that is set again counts the months until its next
        change, and the gain those after it too, as if no rate moves. On a year it changes the fee
        is ₪60 alone.
      </p>
    </>
  );
}
