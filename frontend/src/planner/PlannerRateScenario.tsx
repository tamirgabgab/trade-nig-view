import { Plus, X } from 'lucide-react';

import { apiGet } from '../api/client.ts';
import { parseMacro } from '../api/markets.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import {
  DEFAULT_RATE_SCENARIO,
  usePlannerStore,
  type RateScenarioForm,
  type RateStep,
} from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerNumber } from './PlannerNumber.tsx';
import { formatMonth, maskMonth, parseMonth } from '../components/dateText.ts';
import { PatternField } from '../components/PatternField.tsx';

/** The steps a scenario can have (the API takes 24). */
const MOST_STEPS = 24;

/** Today's Bank of Israel rate and inflation over 12 months, rounded as typed (null: unknown). */
async function today(): Promise<Pick<RateStep, 'rate' | 'inflation'> | null> {
  const values = await apiGet('/markets/macro', parseMacro);
  const value = (id: string) => values.find((v) => v.id === id)?.value ?? null;
  const [rate, inflation] = [value('boi_rate'), value('inflation')];
  if (rate === null || inflation === null) return null;
  return { rate, inflation: Math.round(inflation * 10) / 10 };
}

/**
 * The rate and inflation scenario of the Inflation section (M3, ADR 0093): a box that turns it
 * on, then its steps or the period of history it moves to the plan's first day.
 */
/** The first month of the history a period scenario replays: the CPI series starts in 02/1994. */
const FIRST_PERIOD = '1994-02';

function readPeriod(text: string): { value: string } | { problem: string } {
  const month = parseMonth(text);
  if (month === null) return { problem: 'Not a month: type it as MM/YYYY.' };
  if (month < FIRST_PERIOD)
    return { problem: `Choose a month from ${formatMonth(FIRST_PERIOD)} on.` };
  return { value: month };
}

export function PlannerRateScenario() {
  const inflation = usePlannerStore((s) => s.form.inflation);
  const update = usePlannerStore((s) => s.update);
  const scenario = inflation.scenario;
  const set = (changes: Partial<RateScenarioForm>) => {
    // The form now, not the one rendered: today's values arrive after a render or more.
    const now = usePlannerStore.getState().form.inflation;
    update({ inflation: { ...now, scenario: { ...now.scenario, ...changes } } });
  };
  const steps = scenario.steps;
  const change = (index: number, changes: Partial<RateStep>) => {
    set({ steps: steps.map((step, i) => (i === index ? { ...step, ...changes } : step)) });
  };
  const turnOn = (on: boolean) => {
    set({ on });
    // The first step starts from today's values, unless it was typed already.
    if (on && JSON.stringify(steps) === JSON.stringify(DEFAULT_RATE_SCENARIO.steps)) {
      void today()
        .then((values) => {
          const first = usePlannerStore.getState().form.inflation.scenario.steps;
          if (values !== null && JSON.stringify(first) === JSON.stringify(steps)) {
            set({ steps: [{ month: 0, ...values }, ...first.slice(1)] });
          }
        })
        .catch(() => undefined); // Markets has no values: the default stays, as typed.
    }
  };
  return (
    <>
      <label className={`${panel.check} ${styles.wide}`}>
        <input
          type="checkbox"
          checked={scenario.on}
          onChange={(event) => {
            turnOn(event.target.checked);
          }}
        />
        Use a rate and inflation scenario
      </label>
      {scenario.on && (
        <>
          <div className={styles.grid}>
            <label className={styles.wide}>
              Scenario
              <select
                className={panel.control}
                aria-label="Scenario"
                value={scenario.kind}
                onChange={(event) => {
                  set({ kind: event.target.value === 'period' ? 'period' : 'steps' });
                }}
              >
                <option value="steps">Steps: a rate and an inflation from a month on</option>
                <option value="period">A period of history, moved to the plan’s start</option>
              </select>
            </label>
            {scenario.kind === 'period' && (
              <label>
                Period from
                <PatternField
                  className={panel.control}
                  label="Period from"
                  placeholder="MM/YYYY"
                  parse={readPeriod}
                  format={formatMonth}
                  mask={maskMonth}
                  value={scenario.period}
                  onChange={(period) => {
                    set({ period });
                  }}
                />
              </label>
            )}
          </div>
          {scenario.kind === 'steps' && (
            <>
              <table className={styles.rows} aria-label="Scenario steps">
                <thead>
                  <tr>
                    <th>From month</th>
                    <th>Rate</th>
                    <th>Inflation, a year</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {steps.map((step, index) => (
                    <tr key={index}>
                      <td>
                        {index === 0 ? (
                          '0 (the start)'
                        ) : (
                          <PlannerNumber
                            label={`Step ${String(index + 1)} from month`}
                            value={step.month}
                            min={1}
                            max={1200}
                            onChange={(month) => {
                              change(index, { month });
                            }}
                          />
                        )}
                      </td>
                      <td>
                        <PlannerNumber
                          label={`Step ${String(index + 1)} rate %`}
                          unit="%"
                          value={step.rate}
                          min={-5}
                          max={50}
                          step={0.25}
                          onChange={(rate) => {
                            change(index, { rate });
                          }}
                        />
                      </td>
                      <td>
                        <PlannerNumber
                          label={`Step ${String(index + 1)} inflation %`}
                          unit="%"
                          value={step.inflation}
                          min={-20}
                          max={100}
                          step={0.1}
                          onChange={(inflation) => {
                            change(index, { inflation });
                          }}
                        />
                      </td>
                      <td>
                        {index > 0 && (
                          <button
                            type="button"
                            className={styles.remove}
                            aria-label={`Remove step ${String(index + 1)}`}
                            onClick={() => {
                              set({ steps: steps.filter((_, i) => i !== index) });
                            }}
                          >
                            <X size={14} aria-hidden="true" />
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <button
                type="button"
                className={panel.secondary}
                disabled={steps.length >= MOST_STEPS}
                onClick={() => {
                  const last = steps.at(-1);
                  if (last === undefined) return;
                  set({ steps: [...steps, { ...last, month: last.month + 36 }] });
                }}
              >
                <Plus size={14} aria-hidden="true" />
                Add a step
              </button>
            </>
          )}
          <p className={styles.note}>
            The scenario replaces the index above and every Bank of Israel rate in every tab (prime,
            variable and CPI-linked tracks, indexed deposits and withdrawals, the real-gain tax,
            real values). It starts on the plan’s first day and again on each window’s; the past (an
            apartment bought before) stays on history. Your fixed and variable rates are today’s
            quotes: a track that is not CPI-linked moves by the scenario’s rate on its purchase day
            less today’s. A period keeps its historical rates and must reach the plan’s end. Compare
            shows the plan with and without it.
          </p>
        </>
      )}
    </>
  );
}
