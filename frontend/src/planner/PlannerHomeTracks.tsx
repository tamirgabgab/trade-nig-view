import { Plus, X } from 'lucide-react';
import { useId } from 'react';

import panel from '../components/IndicatorSettingsPanel.module.css';
import {
  newTrack,
  TRACK_RATE,
  usePlannerHomeStore,
  type HomeTrack,
} from '../store/plannerHomeStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';

const TYPES = [
  ['fixed', 'Fixed rate, unlinked'],
  ['fixed_linked', 'Fixed rate, CPI-linked'],
  ['prime', 'Prime'],
  ['variable', 'Variable rate, unlinked'],
  ['variable_linked', 'Variable rate, CPI-linked'],
] as const;

const REPAYMENTS = [
  ['spitzer', 'Spitzer (equal payments)'],
  ['equal_principal', 'Equal principal'],
  ['grace', 'Grace, then Spitzer'],
  ['balloon', 'Balloon (all at the end)'],
] as const;

const RATE_MODES = [
  ['assumed', 'Assumed'],
  ['historical', 'Actual (Bank of Israel)'],
] as const;

/** What a track's rate field holds, by its type. */
function rateLabel(type: HomeTrack['type']): string {
  if (type === 'prime') return 'Spread on prime';
  return type.startsWith('variable') ? 'First rate' : 'Rate';
}

/** Up to three mortgage tracks, and the Bank of Israel rate prime and variable tracks follow. */
export function PlannerHomeTracks() {
  const tracks = usePlannerHomeStore((s) => s.home.tracks);
  const rates = usePlannerHomeStore((s) => s.home.rates);
  const update = usePlannerHomeStore((s) => s.update);
  const change = (index: number, changes: Partial<HomeTrack>) => {
    update({ tracks: tracks.map((t, i) => (i === index ? { ...t, ...changes } : t)) });
  };
  // A rate and inflation scenario (the Market tab's Inflation) sets the rate of every apartment.
  const fromScenario = usePlannerStore((s) => s.form.inflation.scenario.on);
  const assumed = rates.mode === 'assumed' && !fromScenario;
  const id = useId();
  return (
    <Card title="Mortgage" className={styles.section}>
      {tracks.map((track, index) => {
        const name = `Track ${String(index + 1)}`;
        const variable = track.type.startsWith('variable');
        return (
          <div
            key={index}
            role="group"
            aria-labelledby={`${id}-${String(index)}`}
            className={styles.track}
          >
            <h3 id={`${id}-${String(index)}`} className={styles.trackHead}>
              {name}
              <button
                type="button"
                className={styles.remove}
                aria-label={`Remove track ${String(index + 1)}`}
                onClick={() => {
                  update({ tracks: tracks.filter((_, i) => i !== index) });
                }}
              >
                <X size={14} aria-hidden="true" />
              </button>
            </h3>
            <div className={styles.grid}>
              <PlannerSelect
                // An error about the tracks leads to the first one (or to Add track).
                id={index === 0 ? 'planner-home-tracks' : undefined}
                label={`${name} type`}
                text="Type"
                className={styles.wide}
                value={track.type}
                options={TYPES}
                onChange={(type) => {
                  // The field means something else for each type: never carry a rate over.
                  change(index, { type, rate: TRACK_RATE[type] });
                }}
              />
              <PlannerField
                label={`${name} share`}
                text="Share of the loan"
                value={track.share}
                min={0.01}
                max={100_000}
                onChange={(share) => {
                  change(index, { share });
                }}
              />
              <PlannerField
                label={`${name} years`}
                text="Years"
                value={track.years}
                min={1}
                max={40}
                onChange={(years) => {
                  change(index, { years });
                }}
              />
              <PlannerField
                label={`${name} ${rateLabel(track.type).toLowerCase()} %`}
                text={rateLabel(track.type)}
                unit="%"
                value={track.rate}
                min={-5}
                max={30}
                step={0.05}
                onChange={(rate) => {
                  change(index, { rate });
                }}
              />
              <PlannerField
                label={`${name} rate resets every (years)`}
                text="Rate resets every (years)"
                value={track.resetYears}
                min={1}
                max={10}
                disabled={!variable}
                onChange={(resetYears) => {
                  change(index, { resetYears });
                }}
              />
              <PlannerSelect
                label={`${name} repayment`}
                text="Repayment"
                value={track.repayment}
                options={REPAYMENTS}
                onChange={(repayment) => {
                  change(index, { repayment });
                }}
              />
              <PlannerField
                label={`${name} grace months`}
                text="Grace months"
                value={track.graceMonths}
                max={479}
                disabled={track.repayment !== 'grace'}
                onChange={(graceMonths) => {
                  change(index, { graceMonths });
                }}
              />
              <label className={`${panel.check} ${styles.wide}`}>
                <input
                  type="checkbox"
                  aria-label={`${name}: the interest accrues until the principal is paid`}
                  checked={track.graceFull}
                  disabled={track.repayment !== 'grace' && track.repayment !== 'balloon'}
                  onChange={(event) => {
                    change(index, { graceFull: event.target.checked });
                  }}
                />
                The interest accrues, unpaid (full grace)
              </label>
            </div>
          </div>
        );
      })}
      <Button
        id={tracks.length === 0 ? 'planner-home-tracks' : undefined}
        disabled={tracks.length >= 3}
        onClick={() => {
          update({ tracks: [...tracks, newTrack('fixed', 33)] });
        }}
      >
        <Plus size={14} aria-hidden="true" />
        Add track
      </Button>
      <div className={styles.grid}>
        {fromScenario ? (
          <PlannerSelect
            label="Bank of Israel rate"
            value="scenario"
            options={[['scenario', 'From the scenario']]}
            disabled
            onChange={() => undefined}
          />
        ) : (
          <PlannerSelect
            label="Bank of Israel rate"
            value={rates.mode}
            options={RATE_MODES}
            onChange={(mode) => {
              update({ rates: { ...rates, mode } });
            }}
          />
        )}
        <PlannerField
          label="Assumed rate %"
          unit="%"
          text="Assumed rate"
          value={rates.base}
          max={100}
          step={0.25}
          disabled={!assumed}
          onChange={(base) => {
            update({ rates: { ...rates, base } });
          }}
        />
        <PlannerField
          label="Rate shock %"
          unit="%"
          text="Rate shock"
          value={rates.shock}
          min={-10}
          max={20}
          step={0.25}
          disabled={!assumed}
          onChange={(shock) => {
            update({ rates: { ...rates, shock } });
          }}
        />
        <PlannerField
          label="Shock after (months)"
          value={rates.shockAfterMonths}
          max={480}
          disabled={!assumed}
          onChange={(shockAfterMonths) => {
            update({ rates: { ...rates, shockAfterMonths } });
          }}
        />
      </div>
      <p className={styles.note}>
        Prime is the Bank of Israel rate + 1.5%. A variable track moves at each reset by the Bank of
        Israel rate’s change since the last one. A shock moves the assumed rate once, to test the
        payments.
        {fromScenario &&
          ' The rate path (the Market tab’s Inflation) sets the rate now, and moves the fixed and variable quotes by its rate on the purchase day less today’s.'}
      </p>
      <PlannerLearn page="mortgage-tracks">Mortgage tracks</PlannerLearn>
    </Card>
  );
}
