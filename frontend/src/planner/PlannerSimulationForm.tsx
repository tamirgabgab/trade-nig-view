import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import type { SimulationSettings } from './simulation.ts';
import { PlannerLearn } from './PlannerLearn.tsx';
import { Card } from '../components/Card.tsx';
import { GROUPS } from '../store/plannerFollow.ts';
import { PlannerDefaultButtons } from './PlannerDefaultButtons.tsx';
import { PlannerWorldsFields } from './PlannerWorldsFields.tsx';
import { crisisName, isHistory, type Crisis } from './worlds.ts';

const METHODS: readonly (readonly [SimulationSettings['method'], string])[] = [
  ['bootstrap', 'Block bootstrap (history in blocks)'],
  ['stationary', 'Stationary bootstrap (blocks of a random length)'],
  ['iid', 'Single months (history month by month)'],
  ['monte_carlo', 'Monte Carlo (a modelled market)'],
  ['families', 'K2’s family (each asset modelled)'],
  ['regimes', 'Two regimes (a bull and a bear market)'],
];

/** How the market of each method's worlds is made, after "The market is". */
const MARKETS: Record<SimulationSettings['method'], string> = {
  bootstrap: 'the mix’s own history, in blocks',
  stationary: 'the mix’s own history, in blocks of a random length',
  iid: 'the mix’s own history, month by month',
  monte_carlo: 'one modelled asset in shekels, not the mix',
  families: 'each asset of the mix drawn from K2’s family, tied by their correlation',
  regimes: 'one market in shekels that switches between a bull and a bear state, not the mix',
};

interface PlannerSimulationFormProps {
  settings: SimulationSettings;
  onChange: (settings: SimulationSettings) => void;
  /** The crises the plan can play first (null: not in yet). */
  crises: readonly Crisis[] | null;
}

/** Many possible worlds for the same plan: how they are made, and what counts as stress. */
export function PlannerSimulationForm({ settings, onChange, crises }: PlannerSimulationFormProps) {
  const set = (changes: Partial<SimulationSettings>) => {
    onChange({ ...settings, ...changes });
  };
  const { method } = settings;
  const modelled = !isHistory(method);
  // A market's mean and volatility: Monte Carlo's, or K2's family as one market when typed.
  const estimated = method === 'monte_carlo' || method === 'families';
  const oneMarket = method === 'families' && !settings.estimate;
  return (
    <Card title="Simulation" className={styles.section}>
      <div className={styles.grid}>
        <PlannerSelect
          className={styles.wide}
          label="Simulation method"
          text="Method"
          value={settings.method}
          options={METHODS}
          onChange={(method) => {
            set({ method });
          }}
        />
        <PlannerField
          label="Worlds"
          value={settings.runs}
          min={10}
          max={10_000}
          step={100}
          onChange={(runs) => {
            set({ runs });
          }}
        />
        <PlannerField
          label="Seed"
          value={settings.seed}
          max={2_147_483_647}
          step={1}
          onChange={(seed) => {
            set({ seed });
          }}
        />
        {estimated && (
          <>
            <label>
              <input
                type="checkbox"
                checked={settings.estimate}
                onChange={(event) => {
                  set({ estimate: event.target.checked });
                }}
              />
              Estimate the market from the mix’s history
            </label>
            <PlannerField
              label="Market mean % a year"
              unit="%"
              text="Market mean, a year"
              value={settings.mean}
              min={-50}
              max={100}
              step={0.5}
              disabled={settings.estimate}
              onChange={(mean) => {
                set({ mean });
              }}
            />
            <PlannerField
              label="Market volatility % a year"
              unit="%"
              text="Market volatility, a year"
              value={settings.sd}
              max={200}
              step={0.5}
              disabled={settings.estimate}
              onChange={(sd) => {
                set({ sd });
              }}
            />
          </>
        )}
        {modelled && (
          <PlannerField
            label="Correlation of the apartment with the market"
            text="Apartment–market correlation"
            value={settings.correlation}
            min={-1}
            max={1}
            step={0.1}
            onChange={(correlation) => {
              set({ correlation });
            }}
          />
        )}
        <PlannerWorldsFields method={method} choice={settings} set={set} crises={crises} />
        <PlannerField
          label="Block length (months)"
          value={settings.blockMonths}
          min={1}
          max={120}
          onChange={(blockMonths) => {
            set({ blockMonths });
          }}
        />
        <PlannerField
          label="Monthly net income ₪"
          unit="₪"
          text="Monthly net income"
          kind="money"
          value={settings.income}
          step={500}
          onChange={(income) => {
            set({ income });
          }}
        />
        <PlannerField
          label="Payment stress above % of income"
          unit="%"
          text="Stress above, of the income"
          value={settings.stressShare}
          max={100}
          onChange={(stressShare) => {
            set({ stressShare });
          }}
        />
      </div>
      <p className={styles.note}>
        Each world is another history: what a tab marks “historical” is cut from history in blocks,
        what it marks “assumed” is drawn from its mean and spread. The market is{' '}
        {oneMarket
          ? 'one modelled market in shekels at the typed mean and volatility, not the mix'
          : MARKETS[method]}
        .
        {settings.crisis !== '' &&
          ` Each world starts with the crisis (${crisisName(settings, crises)}); Simulate also runs the worlds without it, to compare.`}
      </p>
      <PlannerDefaultButtons target="compare" group={GROUPS.compare} />
      <PlannerLearn page="simulated-worlds">Simulated worlds</PlannerLearn>
    </Card>
  );
}
