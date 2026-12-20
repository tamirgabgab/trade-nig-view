import { format } from '../components/formatNumber.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import type { WithdrawMany, WithdrawRetire } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerFold } from './PlannerFold.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { GROUPS } from '../store/plannerFollow.ts';
import { PlannerDefaultButtons } from './PlannerDefaultButtons.tsx';

const METHODS = [
  ['bootstrap', 'Cut from the mix’s history'],
  ['monte_carlo', 'A modelled market'],
] as const;

interface PlannerWithdrawManyFormProps {
  many: WithdrawMany;
  set: (changes: Partial<WithdrawMany>) => void;
  /** A capital entered, not a plan's: the smallest capital that lasts can be looked for. */
  capital: boolean;
  /** The account grows by an assumed return: a modelled market takes its mean from it. */
  assumed: boolean;
  /** Both phases (M6): their own number of worlds, and the uncertainty of the mean. */
  retire?: WithdrawRetire | undefined;
  setRetire?: ((changes: Partial<WithdrawRetire>) => void) | undefined;
}

/** How the plan is run on many realizations: the worlds of a simulation, and the target share. */
export function PlannerWithdrawManyForm({
  many,
  set,
  capital,
  assumed,
  retire,
  setRetire,
}: PlannerWithdrawManyFormProps) {
  const modelled = many.method === 'monte_carlo';
  const runs = retire?.runs ?? many.runs;
  // Only a mean measured on history has an uncertainty: not a typed one.
  const measured = !modelled || (!assumed && many.estimate);
  const worlds = `${format(runs, 'count')} worlds ${modelled ? 'of a modelled market' : 'cut from the mix’s history'}`;
  return (
    <PlannerFold
      title="History and simulated worlds"
      state={`${worlds}; lasts in ${String(many.sustain)}%`}
      initiallyOpen={false}
    >
      <div className={styles.grid}>
        <PlannerSelect
          className={styles.wide}
          label="The worlds’ market"
          value={many.method}
          options={METHODS}
          onChange={(method) => {
            set({ method });
          }}
        />
        <PlannerField
          label="Worlds"
          value={runs}
          min={10}
          max={5000}
          step={10}
          onChange={(changed) => {
            if (retire === undefined) set({ runs: changed });
            else setRetire?.({ runs: changed });
          }}
        />
        <PlannerField
          label="Seed"
          value={many.seed}
          step={1}
          onChange={(seed) => {
            set({ seed });
          }}
        />
        {!modelled && (
          <PlannerField
            label="Block, months"
            value={many.block}
            min={1}
            max={120}
            step={1}
            onChange={(block) => {
              set({ block });
            }}
          />
        )}
        {modelled && !assumed && (
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={many.estimate}
              onChange={(event) => {
                set({ estimate: event.target.checked });
              }}
            />
            Estimate it from the mix
          </label>
        )}
        {modelled && !assumed && !many.estimate && (
          <PlannerField
            label="Mean % a year"
            unit="%"
            text="Mean, a year"
            value={many.mean}
            min={-50}
            max={100}
            step={0.5}
            onChange={(mean) => {
              set({ mean });
            }}
          />
        )}
        {modelled && (assumed || !many.estimate) && (
          <PlannerField
            label="Volatility % a year"
            unit="%"
            text="Volatility, a year"
            value={many.sd}
            max={200}
            step={1}
            onChange={(sd) => {
              set({ sd });
            }}
          />
        )}
        {retire !== undefined && measured && (
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={retire.uncertain}
              onChange={(event) => {
                setRetire?.({ uncertain: event.target.checked });
              }}
            />
            Shift each world’s mean by its uncertainty
          </label>
        )}
        <PlannerField
          label="Sustainable: lasts in %"
          unit="%"
          text="Sustainable: lasts in"
          value={many.sustain}
          min={50}
          max={100}
          step={1}
          onChange={(sustain) => {
            set({ sustain });
          }}
        />
        {capital && (
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={many.solveCapital}
              onChange={(event) => {
                set({ solveCapital: event.target.checked });
              }}
            />
            Find the capital needed
          </label>
        )}
      </div>
      <p className={styles.note}>
        Run history starts the plan on every month the mix’s history allows; Simulate runs worlds
        cut from that history in blocks or drawn from a modelled market.
        {assumed && ' An assumed return has no history: only the modelled market runs it.'} The
        share is what the sustainable amount, the targets, the horizon and the capital needed must
        last in.
      </p>
      <PlannerDefaultButtons
        target="withdraw"
        // Both phases have their own number of worlds.
        group={retire === undefined ? GROUPS.withdraw : ['retire.runs', 'many.seed', 'many.block']}
      />
      <PlannerLearn page="sustainable-withdrawals">How much can be taken</PlannerLearn>
    </PlannerFold>
  );
}
