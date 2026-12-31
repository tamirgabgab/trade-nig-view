import { X } from 'lucide-react';
import { useId, type ReactNode } from 'react';

import panel from '../components/IndicatorSettingsPanel.module.css';
import {
  TRACK_RATE,
  TRACK_TYPES,
  type TrackTerms,
  type TrackType,
} from '../store/plannerHomeStore.ts';
import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';

const REPAYMENTS = [
  ['spitzer', 'Spitzer (equal payments)'],
  ['equal_principal', 'Equal principal'],
  ['grace', 'Grace, then Spitzer'],
  ['balloon', 'Balloon (all at the end)'],
] as const;

/** What a track's rate field holds, by its type. */
function rateLabel(type: TrackType): string {
  if (type === 'prime') return 'Spread on prime';
  return type.startsWith('variable') ? 'First rate' : 'Rate';
}

/** One mortgage track's fields, of the Apartment and the Mortgage tab. `children`: its size and its
 *  length, which each asks for in its own way. */
export function PlannerTrackFields({
  name,
  track,
  id,
  onChange,
  onRemove,
  children,
}: {
  /** "Track 1". */
  name: string;
  track: TrackTerms;
  /** The first field's, for an error about the tracks. */
  id?: string | undefined;
  onChange: (changes: Partial<TrackTerms>) => void;
  onRemove: () => void;
  children: ReactNode;
}) {
  const heading = useId();
  return (
    <div role="group" aria-labelledby={heading} className={styles.track}>
      <h3 id={heading} className={styles.trackHead}>
        {name}
        <button
          type="button"
          className={styles.remove}
          aria-label={`Remove ${name.toLowerCase()}`}
          onClick={onRemove}
        >
          <X size={14} aria-hidden="true" />
        </button>
      </h3>
      <div className={styles.grid}>
        <PlannerSelect
          id={id}
          label={`${name} type`}
          text="Type"
          className={styles.wide}
          value={track.type}
          options={TRACK_TYPES}
          onChange={(type) => {
            // The field means something else for each type: never carry a rate over.
            onChange({ type, rate: TRACK_RATE[type] });
          }}
        />
        {children}
        <PlannerField
          label={`${name} ${rateLabel(track.type).toLowerCase()} %`}
          text={rateLabel(track.type)}
          unit="%"
          value={track.rate}
          min={-5}
          max={30}
          step={0.05}
          onChange={(rate) => {
            onChange({ rate });
          }}
        />
        <PlannerField
          label={`${name} rate resets every (years)`}
          text="Rate resets every (years)"
          value={track.resetYears}
          min={1}
          max={10}
          disabled={!track.type.startsWith('variable')}
          onChange={(resetYears) => {
            onChange({ resetYears });
          }}
        />
        <PlannerSelect
          label={`${name} repayment`}
          text="Repayment"
          value={track.repayment}
          options={REPAYMENTS}
          onChange={(repayment) => {
            onChange({ repayment });
          }}
        />
        <PlannerField
          label={`${name} grace months`}
          text="Grace months"
          value={track.graceMonths}
          max={479}
          disabled={track.repayment !== 'grace'}
          onChange={(graceMonths) => {
            onChange({ graceMonths });
          }}
        />
        <label className={`${panel.check} ${styles.wide}`}>
          <input
            type="checkbox"
            aria-label={`${name}: the interest accrues until the principal is paid`}
            checked={track.graceFull}
            disabled={track.repayment !== 'grace' && track.repayment !== 'balloon'}
            onChange={(event) => {
              onChange({ graceFull: event.target.checked });
            }}
          />
          The interest accrues, unpaid (full grace)
        </label>
      </div>
    </div>
  );
}
