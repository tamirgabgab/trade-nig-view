import { Plus } from 'lucide-react';

import { fromApartment } from '../store/mortgageStore.ts';
import { newTrack, usePlannerHomeStore, type HomeTrack } from '../store/plannerHomeStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerTrackFields } from './PlannerTrackFields.tsx';
import { MortgageOpen } from './mortgage/MortgageOpen.tsx';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';

const RATE_MODES = [
  ['assumed', 'Assumed'],
  ['historical', 'Actual (Bank of Israel)'],
] as const;

/** Up to three mortgage tracks, and the Bank of Israel rate prime and variable tracks follow. */
export function PlannerHomeTracks() {
  const home = usePlannerHomeStore((s) => s.home);
  const { tracks, rates } = home;
  const update = usePlannerHomeStore((s) => s.update);
  const change = (index: number, changes: Partial<HomeTrack>) => {
    update({ tracks: tracks.map((t, i) => (i === index ? { ...t, ...changes } : t)) });
  };
  // A rate and inflation scenario (the Market tab's Inflation) sets the rate of every apartment.
  const fromScenario = usePlannerStore((s) => s.form.inflation.scenario.on);
  const assumed = rates.mode === 'assumed' && !fromScenario;
  return (
    <Card title="Mortgage" className={styles.section}>
      {tracks.map((track, index) => {
        const name = `Track ${String(index + 1)}`;
        return (
          <PlannerTrackFields
            key={index}
            name={name}
            // An error about the tracks leads to the first one (or to Add track).
            id={index === 0 ? 'planner-home-tracks' : undefined}
            track={track}
            onChange={(changes) => {
              change(index, changes);
            }}
            onRemove={() => {
              update({ tracks: tracks.filter((_, i) => i !== index) });
            }}
          >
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
          </PlannerTrackFields>
        );
      })}
      <div className={styles.buttons}>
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
        <MortgageOpen loan={fromApartment(home)} from="the Apartment tab" />
      </div>
      <div className={styles.grid}>
        {fromScenario ? (
          <PlannerSelect
            label="Bank of Israel rate"
            value="scenario"
            options={[['scenario', 'From the rate path']]}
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
        Prime is the Bank of Israel rate + 1.5%; a shock moves the assumed rate once.
        {fromScenario && ' The rate path (the Market tab’s Inflation) sets the rates.'}
      </p>
      <PlannerLearn page="mortgage-tracks">Mortgage tracks</PlannerLearn>
    </Card>
  );
}
