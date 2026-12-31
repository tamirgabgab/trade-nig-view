import { Plus } from 'lucide-react';

import { Button } from '../../components/Button.tsx';
import { formatDay } from '../../components/calendar.ts';
import { Card } from '../../components/Card.tsx';
import { DateField } from '../../components/DateField.tsx';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { monthsLater } from '../../store/hindsightStore.ts';
import {
  MOST_TRACKS,
  mortgageTrack,
  useMortgageStore,
  type MortgageTrack,
} from '../../store/mortgageStore.ts';
import { newTerms, TRACK_RATE } from '../../store/plannerHomeStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerLearn } from '../PlannerLearn.tsx';
import { fieldError, useFieldProblem } from '../plannerProblem.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerTrackFields } from '../PlannerTrackFields.tsx';

const AMOUNTS = [
  ['left', 'What is left of it today'],
  ['borrowed', 'What was borrowed'],
] as const;

/** The loan: the day it was taken and up to three tracks. */
export function MortgageLoan() {
  const { start, amounts, tracks, track: repaid } = useMortgageStore((s) => s.form);
  const update = useMortgageStore((s) => s.update);
  const problem = useFieldProblem('mortgage_start');
  const change = (index: number, changes: Partial<MortgageTrack>) => {
    update({ tracks: tracks.map((t, i) => (i === index ? { ...t, ...changes } : t)) });
  };
  /** Another kind: a new rate of the same kind, if one was typed, was of the kind before. */
  const offer = ({ to }: MortgageTrack, type: MortgageTrack['type'] | undefined) =>
    type === undefined || to.type !== 'same' ? {} : { to: { ...to, rate: TRACK_RATE[type] } };
  return (
    <Card title="The loan" className={styles.section}>
      <div className={styles.grid}>
        <div className={styles.inline}>
          <span>Taken on</span>
          <DateField
            id="planner-mortgage-start"
            className={panel.control}
            label="Taken on"
            value={start}
            describedBy={problem === null ? undefined : 'planner-mortgage-start-error'}
            onChange={(day) => {
              update({ start: day });
            }}
          />
          {fieldError('planner-mortgage-start', problem)}
        </div>
        <PlannerSelect
          label="A track’s amount is"
          value={amounts}
          options={AMOUNTS}
          onChange={(next) => {
            update({ amounts: next });
          }}
        />
      </div>
      {tracks.map((track, index) => {
        const name = `Track ${String(index + 1)}`;
        return (
          <PlannerTrackFields
            key={index}
            name={name}
            id={index === 0 ? 'planner-mortgage-tracks' : undefined}
            track={track}
            onChange={(changes) => {
              change(index, { ...changes, ...offer(track, changes.type) });
            }}
            onRemove={() => {
              // The repaid track stays the same one, or is the first when it is removed.
              const next = repaid === index ? 0 : repaid > index ? repaid - 1 : repaid;
              update({
                tracks: tracks.filter((_, i) => i !== index),
                track: next,
                ...(repaid === index && { ownAverage: false, ownGranted: false }),
              });
            }}
          >
            <PlannerField
              label={`${name} amount ₪`}
              text={amounts === 'left' ? 'Left today' : 'Borrowed'}
              unit="₪"
              kind="money"
              value={track.amount}
              min={1}
              max={1e12}
              onChange={(amount) => {
                change(index, { amount });
              }}
            />
            <PlannerField
              label={`${name} months from its start`}
              text="Months from its start"
              kind="count"
              value={track.months}
              min={1}
              max={480}
              onChange={(months) => {
                change(index, { months });
              }}
            />
            {start !== '' && (
              <p className={`${styles.note} ${styles.wide}`}>
                Ends on {formatDay(monthsLater(start, Math.round(track.months)))}
              </p>
            )}
          </PlannerTrackFields>
        );
      })}
      <Button
        id={tracks.length === 0 ? 'planner-mortgage-tracks' : undefined}
        disabled={tracks.length >= MOST_TRACKS}
        onClick={() => {
          update({ tracks: [...tracks, mortgageTrack(newTerms('fixed'), 100_000, 288)] });
        }}
      >
        <Plus size={14} aria-hidden="true" />
        Add track
      </Button>
      <PlannerLearn page="mortgage-tracks">Mortgage tracks</PlannerLearn>
    </Card>
  );
}
