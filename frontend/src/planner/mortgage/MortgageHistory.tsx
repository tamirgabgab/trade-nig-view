import { useState } from 'react';

import {
  sweepMortgage,
  type MortgageHistory as History,
  type MortgageMix,
  type MortgageOption,
  type MortgageSweepRequest,
} from '../../api/mortgage.ts';
import { Button } from '../../components/Button.tsx';
import { datesIn, formatDay } from '../../components/calendar.ts';
import { DateField } from '../../components/DateField.tsx';
import { format } from '../../components/formatNumber.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { partText } from '../../portfolio/ledgerView.ts';
import { toMortgage, type MortgageForm } from '../../store/mortgageStore.ts';
import { toRequest, usePlannerStore } from '../../store/plannerStore.ts';
import { useUiStore } from '../../store/uiStore.ts';
import styles from '../Planner.module.css';
import { PlannerError } from '../PlannerError.tsx';
import { inline, percent, span } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerHistogram } from '../PlannerHistogram.tsx';
import { PlannerProgress } from '../PlannerProgress.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerStory } from '../PlannerStory.tsx';
import { PlannerTable } from '../PlannerTable.tsx';
import { useAnswer } from '../useAnswer.ts';
import {
  byRate,
  disagree,
  FIELDS,
  historyFile,
  historyStory,
  lengthsOf,
  MEASURES,
  shown,
  spreadOf,
  valuesOf,
  type Measure,
} from './mortgageStarts.ts';
import { AGAINST, WAYS } from './mortgageWords.ts';

const TITLE = 'Every start in history';
const INTO = [
  ['mix', 'The Market tab’s mix'],
  ['portfolio', 'Today’s portfolio'],
] as const;
const STEPS = [
  ['1', 'Month'],
  ['3', '3 months'],
  ['6', '6 months'],
  ['12', '12 months'],
] as const;

/**
 * The loan of a run moved to every start there is history for (MG3, ADR 0302), the money going into
 * the Market tab's mix or into today's portfolio. Computed in the background; what it is asked is
 * the run's and the fields here, and a change of either drops the answer.
 */
export function MortgageHistory({ form }: { form: MortgageForm }) {
  const [into, setInto] = useState<(typeof INTO)[number][0]>('mix');
  const [step, setStep] = useState<(typeof STEPS)[number][0]>('1');
  const [first, setFirst] = useState('');
  const [last, setLast] = useState('');
  const [follow, setFollow] = useState(true);
  const [view, setView] = useState<View>({ months: null, after: 'shorter', measure: 'ahead' });
  const market = usePlannerStore((s) => s.form);
  const { assets, use_fx, fx_source, fees, taxes, fill } = toRequest(market);
  const mix: MortgageMix = { assets, use_fx, fx_source: fx_source ?? null, fees, taxes, fill };
  const request: MortgageSweepRequest = {
    ...toMortgage({ ...form, money: 'new' }),
    first_start: first === '' ? null : first,
    last_start: last === '' ? null : last,
    step_months: Number(step),
    follow_rates: follow,
  };
  const now = JSON.stringify([request, into === 'mix' && mix]);
  const {
    got: answer,
    running,
    problem,
    job,
    start,
  } = useAnswer<History, string>('mortgage', 'history', `Mortgage: ${inline(TITLE)}`, now);
  // A run again hides the one before it, and a refusal does.
  const got = running || problem !== null ? null : answer;
  const whole = assets.reduce((sum, a) => sum + a.weight, 0);
  return (
    <section aria-label={TITLE}>
      {got === null ? (
        <h2 className={styles.heading}>{TITLE}</h2>
      ) : (
        <PlannerHeading csv="mortgage history" rows={historyFile(got)} fields={FIELDS}>
          {TITLE}
        </PlannerHeading>
      )}
      <p className={styles.note}>
        The same repayment, made at every start there is history for: as much is left, for as long,
        with the Bank of Israel rate, the prices and the market of those months. All the loans of a
        histogram are of one length, and only their start moves.
      </p>
      <div className={styles.grid}>
        <PlannerSelect
          label="The money goes into"
          className={styles.wide}
          value={into}
          options={INTO}
          onChange={setInto}
        />
        <PlannerSelect label="A start every" value={step} options={STEPS} onChange={setStep} />
        <div className={styles.inline}>
          <span>From (empty: the first there is)</span>
          <DateField
            label="First start"
            className={panel.control}
            value={first}
            optional
            onChange={setFirst}
          />
        </div>
        <div className={styles.inline}>
          <span>To (empty: the last)</span>
          <DateField
            label="Last start"
            className={panel.control}
            value={last}
            optional
            onChange={setLast}
          />
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={follow}
            onChange={(event) => {
              setFollow(event.target.checked);
            }}
          />
          The rates move with the Bank of Israel’s
        </label>
      </div>
      {into === 'mix' ? (
        <p className={styles.note}>
          {assets.length === 0
            ? 'The Market tab has no asset. '
            : `${assets.map((a) => `${a.symbol} ${percent(a.weight / whole)}`).join(', ')}, with the Market tab’s fees and tax on dividends. `}
          <Button
            size="sm"
            onClick={() => {
              useUiStore.getState().openPage('planner', 'market');
            }}
          >
            Change the mix
          </Button>
        </p>
      ) : (
        <p className={styles.note}>
          Your securities by their part today, brought back to it every month, since 2000; before a
          young one had prices, its stand-in of the Stress tab. No cash, no fees.
        </p>
      )}
      {running ? (
        <PlannerProgress label={TITLE} progress={job.progress} onCancel={job.cancel} />
      ) : (
        // Also after an answer: the portfolio may have changed since.
        <Button
          disabled={into === 'mix' && assets.length === 0}
          onClick={() => {
            start(now, (watch) => sweepMortgage(request, into === 'mix' ? mix : null, watch));
          }}
        >
          Run every start
        </Button>
      )}
      {problem !== null && <PlannerError problem={problem} />}
      {got !== null && <Answer got={got} view={view} onView={setView} />}
    </section>
  );
}

/** What is looked at in an answer: it stays for the next one. */
interface View {
  /** The loans' length; null: the first there is. */
  months: string | null;
  after: MortgageOption['after'];
  measure: Measure;
}

function Answer(props: { got: History; view: View; onView: (view: View) => void }) {
  const { got, view, onView } = props;
  const { months, after, measure } = view;
  const lengths = lengthsOf(got);
  const sweep = lengths.find((s) => String(s.months) === months) ?? lengths[0];
  if (sweep === undefined) return null; // the run is refused when no length has a start
  const groups = byRate(sweep.windows)
    .map(({ name, windows }) => ({ name, values: valuesOf(windows, after, measure) }))
    .filter(({ values }) => values.length > 0);
  const named = (n: number) => `${span(n)}${n === got.own ? ' (yours)' : ''}`;
  const rows = got.sweeps.map((s) => ({
    ...s,
    got: spreadOf(valuesOf(s.windows, after, measure)),
  }));
  const flips = disagree(sweep.windows, after);
  const [begin, end] = [sweep.windows[0], sweep.windows.at(-1)];
  return (
    <>
      <PlannerStory
        tab="mortgage"
        sentence={historyStory(got, after)}
        warnings={got.warnings}
        assumptions={got.assumptions}
      />
      <div className={styles.grid}>
        <PlannerSelect
          label="Loans of"
          value={String(sweep.months)}
          options={lengths.map((s) => [String(s.months), named(s.months)] as const)}
          onChange={(value) => {
            onView({ ...view, months: value });
          }}
        />
        <PlannerSelect
          label="Against"
          value={after}
          options={[
            ['shorter', WAYS.shorter],
            ['lower', WAYS.lower],
          ]}
          onChange={(value) => {
            onView({ ...view, after: value });
          }}
        />
        <PlannerSelect
          label="Measured in"
          className={styles.wide}
          value={measure}
          options={MEASURES}
          onChange={(value) => {
            onView({ ...view, measure: value });
          }}
        />
      </div>
      {groups.length > 0 && (
        <PlannerHistogram
          key={`${String(sweep.months)}:${after}:${measure}`}
          samples={groups.map((g) => g.values)}
          names={groups.map((g) => g.name)}
          measure={
            measure === 'ahead'
              ? `money investing leaves above ${AGAINST[after]}`
              : `yearly return above the one needed against ${AGAINST[after]}`
          }
          format={(value) => shown(measure, value)}
          step={measure === 'ahead' ? 1000 : 0.1}
          over="starts"
          from={0}
        />
      )}
      <p className={styles.note}>
        {format(sweep.windows.length, 'count')} starts from {formatDay(begin?.start ?? '')} to{' '}
        {formatDay(end?.start ?? '')} hold only about{' '}
        <strong>{format(sweep.separate, 'number')} separate loans</strong>: two starts beside each
        other are nearly the same years. So this is how history went, and little about the next
        years. {sweep.before !== null && `Earlier starts cannot run: ${datesIn(sweep.before)}. `}
        {sweep.after !== null && `Later starts cannot run: ${datesIn(sweep.after)}.`}
      </p>
      <h3 className={styles.heading}>Every length</h3>
      <PlannerTable
        label="Every length"
        columns={[
          ['Loans of', (r) => named(r.months)],
          ['Starts', (r) => format(r.windows.length, 'count')],
          ['Separate, about', (r) => format(r.separate, 'number')],
          [
            measure === 'ahead' ? 'Investing ahead' : 'Passed the return needed',
            (r) => percent(r.got?.ahead),
          ],
          ['A tenth are below', (r) => (r.got === null ? '—' : shown(measure, r.got.low))],
          ['Half are below', (r) => (r.got === null ? '—' : shown(measure, r.got.middle))],
          ['A tenth are above', (r) => (r.got === null ? '—' : shown(measure, r.got.high))],
        ]}
        rows={rows}
      />
      <p className={styles.note}>
        {rows
          .filter((r) => r.windows.length === 0)
          .map((r) => `No loan of ${span(r.months)}: ${datesIn(r.before ?? '')}. `)}
        {measure === 'points'
          ? 'What the money made a year after its fees, less the constant return it needed.'
          : 'What investing leaves above repaying at the end, after tax, in the money of the day of the repayment.'}
        {flips > 0 &&
          ` In ${format(flips, 'count')} of the ${format(sweep.windows.length, 'count')} loans of ${span(sweep.months)} the two measures disagree: the money passed the return it needed and still left less, or the other way round, because the payments saved were invested later, at other prices. The shekels are what was left.`}
      </p>
      {got.mix !== undefined && (
        <>
          <h3 className={styles.heading}>The portfolio, from {formatDay(got.since ?? '')}</h3>
          <PlannerTable
            label="The portfolio of the sweep"
            columns={[
              ['Security', (m) => m.symbol],
              ['Its part', (m) => format(m.weight_pct, 'percent')],
              [
                'Its own prices from',
                (m) => formatDay(m.parts.find((p) => p.how === null)?.first ?? '') || '—',
              ],
              [
                'Before them',
                (m) =>
                  m.parts
                    .filter((p) => p.how !== null)
                    .map(partText)
                    .join('; ') || 'Nothing',
              ],
            ]}
            rows={got.mix}
          />
        </>
      )}
    </>
  );
}
