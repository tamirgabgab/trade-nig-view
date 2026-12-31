import { Card } from '../../components/Card.tsx';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import {
  hasDiscounting,
  newType,
  useMortgageStore,
  type MortgageTrack,
  type NewLoan,
} from '../../store/mortgageStore.ts';
import { TRACK_RATE, TRACK_TYPES } from '../../store/plannerHomeStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerFold } from '../PlannerFold.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { MortgageAverages } from './MortgageAverages.tsx';
import { MortgageDay } from './MortgageDay.tsx';
import { trackName } from './mortgageWords.ts';

const TYPES = [['same', 'The same kind'], ...TRACK_TYPES] as const;
const RATES = [
  ['average', 'Today’s average'],
  ['typed', 'Typed'],
] as const;
const LENGTHS = [
  ['left', 'As long as is left'],
  ['typed', 'Typed'],
] as const;
const FEES = [
  ['cash', 'In cash, on the day'],
  ['loan', 'Added to the new loan'],
] as const;

/** What the loan is replaced by (MG4): the day, what is paid on it, and the offer for each track. */
export function MortgageOffers() {
  const { tracks, feeInLoan, costs } = useMortgageStore((s) => s.form);
  const update = useMortgageStore((s) => s.update);
  const change = (index: number, changes: Partial<NewLoan>) => {
    update({
      tracks: tracks.map((t, i) => (i === index ? { ...t, to: { ...t.to, ...changes } } : t)),
    });
  };
  return (
    <Card title="The new loan" className={styles.section}>
      <div className={styles.grid}>
        <MortgageDay notice="Ten days’ notice given, or the same bank lends" />
        <PlannerSelect
          label="The fee is paid"
          value={feeInLoan ? 'loan' : 'cash'}
          options={FEES}
          onChange={(how) => {
            update({ feeInLoan: how === 'loan' });
          }}
        />
        <PlannerField
          label="Other costs ₪"
          text="Other costs"
          unit="₪"
          kind="money"
          value={costs}
          max={1e9}
          onChange={(next) => {
            update({ costs: next });
          }}
        />
      </div>
      {tracks.map((track, index) => (
        <Offer
          key={index}
          id={index === 0 ? 'planner-mortgage-new' : undefined}
          title={trackName(tracks, index)}
          name={`Track ${String(index + 1)}`}
          track={track}
          onChange={(changes) => {
            change(index, changes);
          }}
        />
      ))}
    </Card>
  );
}

/** One track's offer: whether it is refinanced, into what, at which rate and for how long. */
function Offer({
  id,
  title,
  name,
  track,
  onChange,
}: {
  id: string | undefined;
  title: string;
  name: string;
  track: MortgageTrack;
  onChange: (changes: Partial<NewLoan>) => void;
}) {
  const { to } = track;
  const type = newType(track, to);
  return (
    <div className={styles.track}>
      <label className={panel.check}>
        <input
          id={id}
          type="checkbox"
          aria-label={`Refinance ${title}`}
          checked={to.on}
          onChange={(event) => {
            onChange({ on: event.target.checked });
          }}
        />
        {title}
      </label>
      {to.on && (
        <>
          <div className={styles.grid}>
            <PlannerSelect
              label={`${name} is replaced by`}
              text="Replaced by"
              className={styles.wide}
              value={to.type}
              options={TYPES}
              onChange={(next) => {
                // As in the loan: a rate typed for another kind means something else.
                onChange({ type: next, rate: TRACK_RATE[next === 'same' ? track.type : next] });
              }}
            />
            {to.type !== 'same' && type.startsWith('variable') && (
              <PlannerField
                label={`${name} new rate resets every (years)`}
                text="Rate resets every (years)"
                value={to.resetYears}
                min={1}
                max={10}
                onChange={(resetYears) => {
                  onChange({ resetYears });
                }}
              />
            )}
            <PlannerSelect
              label={`${name} new rate`}
              text={type === 'prime' ? 'New spread on prime' : 'New rate'}
              value={to.ownRate ? 'typed' : 'average'}
              options={RATES}
              onChange={(from) => {
                onChange({ ownRate: from === 'typed' });
              }}
            />
            {to.ownRate && (
              <PlannerField
                label={`${name} new rate %`}
                text={type === 'prime' ? 'Spread on prime' : 'Rate'}
                unit="%"
                value={to.rate}
                min={type === 'prime' ? -5 : 0}
                max={30}
                step={0.05}
                onChange={(rate) => {
                  onChange({ rate });
                }}
              />
            )}
            <PlannerSelect
              label={`${name} new length`}
              text="New length"
              value={to.ownMonths ? 'typed' : 'left'}
              options={LENGTHS}
              onChange={(from) => {
                onChange({ ownMonths: from === 'typed' });
              }}
            />
            {to.ownMonths && (
              <PlannerField
                label={`${name} new length in months`}
                text="Months from then"
                kind="count"
                value={to.months}
                min={1}
                max={480}
                onChange={(months) => {
                  onChange({ months });
                }}
              />
            )}
          </div>
          {['grace', 'balloon'].includes(track.repayment) && (
            <p className={styles.note}>The new loan has equal payments from its first month.</p>
          )}
          {hasDiscounting(track) && (
            <PlannerFold
              title={`${name}: the fee’s average rates`}
              state={to.ownAverage || to.ownGranted ? 'Typed' : 'The Bank of Israel’s'}
              initiallyOpen={to.ownAverage || to.ownGranted}
            >
              <div className={styles.grid}>
                <MortgageAverages name={`${name}: `} of={to} onChange={onChange} />
              </div>
            </PlannerFold>
          )}
        </>
      )}
    </div>
  );
}
