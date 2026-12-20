import { DISTRIBUTIONS } from '../api/synthetic.ts';
import { format } from '../components/formatNumber.ts';
import { DateField } from '../components/DateField.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import {
  isHistory,
  type Crisis,
  type FamilyShape,
  type Regime,
  type WorldMethod,
  type WorldsChoice,
} from './worlds.ts';

const FAMILIES = DISTRIBUTIONS.map((d) => [d.id, d.label] as const);
const CUSTOM = 'custom';

interface PlannerWorldsFieldsProps {
  method: WorldMethod;
  choice: WorldsChoice;
  set: (changes: Partial<WorldsChoice>) => void;
  /** The crises the plan can play first, each with why not; null: not in yet. */
  crises: readonly Crisis[] | null;
  /** Why no crisis is played first here (both phases): said in place of the select. */
  noCrisis?: string | undefined;
}

/** TY6's fields beside a simulation's method, inside its form's grid: K2's family, the two
 *  regimes, history rescaled, and a crisis first. */
export function PlannerWorldsFields({
  method,
  choice,
  set,
  crises,
  noCrisis,
}: PlannerWorldsFieldsProps) {
  const { family } = choice;
  const setFamily = (changes: Partial<FamilyShape>) => {
    set({ family: { ...family, ...changes } });
  };
  const regime = (state: 'bull' | 'bear', name: string) => {
    const value = choice[state];
    const change = (changes: Partial<Regime>) => {
      set({ [state]: { ...value, ...changes } });
    };
    return (
      <>
        <PlannerField
          label={`${name} mean % a year`}
          unit="%"
          text={`${name} mean, a year`}
          value={value.mean}
          min={-90}
          max={200}
          step={1}
          onChange={(mean) => {
            change({ mean });
          }}
        />
        <PlannerField
          label={`${name} volatility % a year`}
          unit="%"
          text={`${name} volatility, a year`}
          value={value.sd}
          max={200}
          step={1}
          onChange={(sd) => {
            change({ sd });
          }}
        />
        <PlannerField
          label={`${name} stays % a month`}
          unit="%"
          text={`${name} stays, a month`}
          value={value.stay}
          max={99.9}
          step={1}
          onChange={(stay) => {
            change({ stay });
          }}
        />
      </>
    );
  };
  const listed = crises?.find((c) => c.id === choice.crisis);
  return (
    <>
      {method === 'families' && (
        <>
          <PlannerSelect
            label="Family"
            value={family.distribution}
            options={FAMILIES}
            onChange={(distribution) => {
              setFamily({ distribution });
            }}
          />
          {family.distribution === 'student_t' && (
            <PlannerField
              label="Degrees of freedom ν"
              value={family.df}
              min={2.5}
              max={100}
              step={0.5}
              onChange={(df) => {
                setFamily({ df });
              }}
            />
          )}
          {family.distribution === 'skew_normal' && (
            <PlannerField
              label="Skew α"
              value={family.skew}
              min={-20}
              max={20}
              step={1}
              onChange={(skew) => {
                setFamily({ skew });
              }}
            />
          )}
          <PlannerField
            label="Memory φ (AR(1))"
            value={family.memory}
            min={-0.9}
            max={0.9}
            step={0.05}
            onChange={(memory) => {
              setFamily({ memory });
            }}
          />
          <PlannerField
            label="Jumps a year λ"
            value={family.jumps_per_year}
            max={50}
            step={1}
            onChange={(jumps) => {
              setFamily({ jumps_per_year: jumps });
            }}
          />
          {family.jumps_per_year > 0 && (
            <>
              <PlannerField
                label="Jump mean %"
                unit="%"
                text="Jump mean"
                value={family.jump_mean_pct}
                min={-50}
                max={50}
                step={1}
                onChange={(mean) => {
                  setFamily({ jump_mean_pct: mean });
                }}
              />
              <PlannerField
                label="Jump spread %"
                unit="%"
                text="Jump spread"
                value={family.jump_sd_pct}
                max={50}
                step={1}
                onChange={(sd) => {
                  setFamily({ jump_sd_pct: sd });
                }}
              />
            </>
          )}
          <PlannerField
            label="GARCH α (shock)"
            value={family.garch_alpha}
            max={0.5}
            step={0.01}
            onChange={(alpha) => {
              setFamily({ garch_alpha: alpha });
            }}
          />
          <PlannerField
            label="GARCH β (persistence)"
            value={family.garch_beta}
            max={0.99}
            step={0.01}
            onChange={(beta) => {
              setFamily({ garch_beta: beta });
            }}
          />
        </>
      )}
      {method === 'regimes' && (
        <>
          {regime('bull', 'Bull')}
          {regime('bear', 'Bear')}
        </>
      )}
      {isHistory(method) && (
        <>
          <label className={[panel.check, styles.wide].join(' ')}>
            <input
              type="checkbox"
              checked={choice.rescale}
              onChange={(event) => {
                set({ rescale: event.target.checked });
              }}
            />
            Rescale history’s months to a typed mean and volatility
          </label>
          {choice.rescale && (
            <>
              <PlannerField
                label="Rescaled mean % a year"
                unit="%"
                text="Rescaled mean, a year"
                value={choice.rescaleMean}
                min={-50}
                max={100}
                step={0.5}
                onChange={(rescaleMean) => {
                  set({ rescaleMean });
                }}
              />
              <PlannerField
                label="Rescaled volatility % a year"
                unit="%"
                text="Rescaled volatility, a year"
                value={choice.rescaleVol}
                min={0.5}
                max={200}
                step={0.5}
                onChange={(rescaleVol) => {
                  set({ rescaleVol });
                }}
              />
            </>
          )}
        </>
      )}
      {noCrisis === undefined ? (
        <label className={styles.wide}>
          A crisis first
          <select
            className={panel.control}
            aria-label="A crisis first"
            value={choice.crisis}
            onChange={(event) => {
              const id = event.target.value;
              const picked = crises?.find((c) => c.id === id);
              set(
                picked === undefined
                  ? { crisis: id }
                  : { crisis: id, crisisStart: picked.start, crisisMonths: picked.months },
              );
            }}
          >
            <option value="">None</option>
            {crises === null
              ? choice.crisis !== '' &&
                choice.crisis !== CUSTOM && (
                  // The list is not in yet: the chosen one by its window.
                  <option value={choice.crisis}>
                    {choice.crisisStart.slice(0, 7)} for {format(choice.crisisMonths, 'count')}{' '}
                    months
                  </option>
                )
              : crises.map((c) => (
                  <option key={c.id} value={c.id} disabled={c.reason !== null}>
                    {c.region} {c.name}
                    {c.reason === null ? '' : ` (${c.reason})`}
                  </option>
                ))}
            <option value={CUSTOM}>A window of my own</option>
          </select>
        </label>
      ) : (
        <p className={[styles.note, styles.wide].join(' ')}>{noCrisis}</p>
      )}
      {noCrisis === undefined && choice.crisis === CUSTOM && (
        <>
          <label>
            Crisis starts
            <DateField
              label="Crisis starts"
              className={panel.control}
              value={choice.crisisStart}
              onChange={(crisisStart) => {
                set({ crisisStart });
              }}
            />
          </label>
          <PlannerField
            label="Crisis months"
            value={choice.crisisMonths}
            min={1}
            max={240}
            step={1}
            onChange={(crisisMonths) => {
              set({ crisisMonths });
            }}
          />
        </>
      )}
      {noCrisis === undefined && listed?.reason != null && (
        <p className={[styles.note, styles.wide].join(' ')} role="status">
          {listed.reason}
        </p>
      )}
    </>
  );
}
