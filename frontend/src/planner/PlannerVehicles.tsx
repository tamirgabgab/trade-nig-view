import panel from '../components/IndicatorSettingsPanel.module.css';
import { usePlannerStore, type VehicleTerms } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerNumber } from './PlannerNumber.tsx';

const FIELDS: {
  key: keyof VehicleTerms;
  label: string;
  max: number;
  step: number;
  kind?: 'money';
}[] = [
  { key: 'ceiling', label: 'Ceiling ₪ a year (2026)', max: 10_000_000, step: 1000, kind: 'money' },
  { key: 'management', label: 'Management fee % a year', max: 100, step: 0.05 },
  { key: 'deposit', label: 'Deposit fee %', max: 100, step: 0.05 },
  { key: 'gains', label: 'Tax on the gain %', max: 100, step: 1 },
];

const VEHICLES = [
  { key: 'study', name: 'Study fund' },
  { key: 'provident', name: 'Provident fund' },
] as const;

/** The same deposits in a study fund and a provident fund, beside the market account (M5). */
export function PlannerVehicles() {
  const vehicles = usePlannerStore((s) => s.form.vehicles);
  const update = usePlannerStore((s) => s.update);
  return (
    <fieldset className={styles.section}>
      <legend>Savings vehicles</legend>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={vehicles.on}
          onChange={(event) => {
            update({ vehicles: { ...vehicles, on: event.target.checked } });
          }}
        />
        Compare with a study fund and a provident fund
      </label>
      {vehicles.on &&
        VEHICLES.map(({ key, name }) => (
          <div key={key} className={styles.grid} role="group" aria-label={name}>
            {FIELDS.map((field) => (
              <label key={field.key}>
                {`${name}: ${field.label}`}
                <PlannerNumber
                  label={`${name} ${field.label}`}
                  kind={field.kind}
                  value={vehicles[key][field.key]}
                  max={field.max}
                  step={field.step}
                  onChange={(value) => {
                    update({
                      vehicles: { ...vehicles, [key]: { ...vehicles[key], [field.key]: value } },
                    });
                  }}
                />
              </label>
            ))}
          </div>
        ))}
      {vehicles.on && (
        <p className={styles.note}>
          The defaults are 2026’s ceilings and the funds’ published average fees. Each year’s
          ceiling is 2026’s moved by the plan’s inflation.
        </p>
      )}
    </fieldset>
  );
}
