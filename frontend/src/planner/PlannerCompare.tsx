import { useEffect, useEffectEvent, useRef, useState } from 'react';
import { isStopped } from '../api/jobs.ts';
import { useShallow } from 'zustand/react/shallow';

import {
  runScenario,
  simulateCrises,
  simulateScenario,
  studyScenario,
  type ScenarioRequest,
  type ScenarioResult,
  type SimulationResult,
  type StudyResult,
} from '../api/planner.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { homesOf, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import {
  formsOf,
  linked,
  SLOTS,
  usePlannerStore,
  type PlannerForm,
} from '../store/plannerStore.ts';
import { optionNames, scenarioEffect, toScenario, type ScenarioEffect } from './compare.ts';
import { PlannerObjective } from './PlannerObjective.tsx';
import styles from './Planner.module.css';
import { PlannerProgress } from './PlannerProgress.tsx';
import { useJob } from './useJob.ts';
import { PlannerField } from './PlannerField.tsx';
import { PlannerScenario } from './PlannerScenario.tsx';
import { PlannerScenarioEffect } from './PlannerScenarioEffect.tsx';
import { PlannerScenarios } from './PlannerScenarios.tsx';
import { PlannerSimulation } from './PlannerSimulation.tsx';
import { PlannerSimulationForm } from './PlannerSimulationForm.tsx';
import { PlannerStudy } from './PlannerStudy.tsx';
import { toSimulation } from './simulation.ts';
import { compareCrisisRows, type CrisisRow } from './crisisRows.ts';
import { PlannerCrisisEffect } from './PlannerCrisisEffect.tsx';
import { crisisName, useCrises } from './worlds.ts';
import { useHomeTaxes } from './useHomeTaxes.ts';
import { PlannerGuide } from './PlannerGuide.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { DateField } from '../components/DateField.tsx';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';
import { PlannerError } from './PlannerError.tsx';
import { PlannerCompareSummary } from './PlannerCompareSummary.tsx';
import { problemOf, type PlannerProblem } from './plannerProblem.tsx';
import { inBackground } from '../store/plannerSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

type Status = 'idle' | 'comparing' | 'studying' | 'simulating';
/** The names of the two options and the rents of their apartments, as a comparison ran. */
interface Shown {
  names: [string, string];
  rents: number[];
  /** What a rate and inflation scenario is compared with: the index chosen without it. */
  without: string;
  /** Counts the requests, so each simulation's chart starts fresh. */
  run: number;
}
const STEPS = [1, 3, 6, 12];
/** What an option can contain, with the checkbox of each. */
const CONTENTS = [
  ['home', 'apartment'],
  ['deposits', 'its own market deposits'],
] as const;
/** A fraction as a percentage with two decimals, for a number field. */
const percentOf = (fraction: number) => Math.round(fraction * 10_000) / 100;
/** The win map's columns, in years. */
const HORIZONS = [5, 10, 15, 20, 25, 30];

/**
 * The planner's comparison of its two options, each made of its own tabs: for the plan as
 * entered (POST /api/planner/run), for every start history allows (POST /api/planner/study) and
 * over many simulated worlds (POST /api/planner/simulate).
 */
/** What runs in place of a rate and inflation scenario: the index chosen without it. */
function withoutText({ mode, mean, sd, random }: PlannerForm['inflation']): string {
  if (mode === 'historical') return 'the actual CPI';
  const yearly = `assumed inflation of ${String(mean)}% a year`;
  return random && sd > 0 ? `a drawn path of ${yearly} (σ ${String(sd)}%)` : yearly;
}

export function PlannerCompare({ hidden }: { hidden: boolean }) {
  // While option B is the same as option A, both are read from A's forms.
  const same = usePlannerStore((s) => s.same);
  const market = linked(same, usePlannerStore(useShallow(formsOf)));
  const homes = linked(same, usePlannerHomeStore(useShallow(homesOf)));
  const contents = usePlannerStore((s) => s.contents);
  const {
    discount,
    firstStart,
    lastStart,
    step,
    followRates,
    simulation: settings,
    objective,
  } = usePlannerStore((s) => s.compare);
  const { setContents, setCompare } = usePlannerStore.getState();
  const { both } = useHomeTaxes();
  const taxes = both && linked(same, both);
  const [status, setStatus] = useState<Status>('idle');
  // A Simulate below Settings' threshold runs in the request: nothing to show or cancel (DEF8).
  const [watched, setWatched] = useState(false);
  // A thousand worlds take seconds: in the background, with their progress (M8).
  const job = useJob('planner:compare', 'Compare', 'compare');
  const threshold = useSettingsStore((s) => s.planner.background_from_worlds);
  const [scenario, setScenario] = useState<ScenarioResult | null>(null);
  // With a rate and inflation scenario: the comparison without it, and the scenario's path.
  const [effect, setEffect] = useState<ScenarioEffect | null>(null);
  const [study, setStudy] = useState<StudyResult | null>(null);
  const [simulation, setSimulation] = useState<SimulationResult | null>(null);
  // A crisis first: the same worlds without it beside them, and the crisis's name.
  const [crisis, setCrisis] = useState<{ name: string; rows: CrisisRow[] } | null>(null);
  const [error, setError] = useState<PlannerProblem | null>(null);
  // What the results were made under: a later edit of the forms must not relabel them.
  const [shown, setShown] = useState<Shown>({
    names: ['Apartment', 'Market'],
    rents: [],
    without: '',
    run: 0,
  });

  const bought = SLOTS.filter((slot) => contents[slot].home).map((slot) => homes[slot]);
  const request =
    taxes === null
      ? null
      : toScenario({ market, home: homes, taxes, contents, discount, objective });
  const ready =
    request !== null && request.end !== '' && bought.every((h) => h.start !== '' && h.end !== '');
  const worlds = request === null ? null : { ...request, ...toSimulation(settings, followRates) };
  // The crisis is not part of what decides which crises can be played.
  const crises = useCrises(worlds && { ...worlds, stress: null }, simulateCrises, !hidden && ready);
  const start = (next: Status, work: (request: ScenarioRequest, next: Shown) => Promise<void>) => {
    if (!ready) return;
    setStatus(next);
    setError(null);
    work(request, {
      names: optionNames(contents),
      rents: bought.filter((h) => h.rent.mode !== 'none').map((h) => h.rent.monthly),
      without: withoutText(market.a.inflation),
      run: shown.run + 1,
    })
      .then(() => {
        job.finish(true);
      })
      .catch((cause: unknown) => {
        job.finish(false);
        // Cancelled: the results on screen stay.
        if (isStopped(cause)) return;
        // The plan failed: its simulation, if any, need not finish.
        job.cancel();
        setError(problemOf(cause));
        // Never an error above the results of an earlier, different comparison.
        setScenario(null);
        setEffect(null);
        setStudy(null);
        setSimulation(null);
        setCrisis(null);
      })
      .finally(() => {
        setStatus('idle');
      });
  };
  // The run without the scenario can fail where the one with it did not (e.g. history before
  // 1994): the comparison stays, with the reason above it.
  const effectOf = (request: ScenarioRequest, one: ScenarioResult) =>
    scenarioEffect(request, one).catch((cause: unknown) => {
      const reason = cause instanceof Error ? cause.message : 'the request failed';
      setError({ message: `Without the rate path: ${reason}` });
      return null;
    });
  const compare = () => {
    start('comparing', async (request, next) => {
      const one = await runScenario(request);
      setEffect(await effectOf(request, one));
      setScenario(one);
      setStudy(null);
      setSimulation(null);
      setCrisis(null);
      setShown(next);
    });
  };
  // A loaded scenario runs the basic comparison once its forms are on screen and the tax tables
  // are in (the latest load wins). One that cannot run leaves Compare disabled, as when typed.
  const pendingRun = useRef(false);
  // A render even when the loaded forms equal those on screen: the run waits for one.
  const [, setLoads] = useState(0);
  const loaded = () => {
    pendingRun.current = true;
    setLoads((n) => n + 1);
  };
  const runLoaded = useEffectEvent(() => {
    // Not alongside a run still going: it would finish last over the loaded plan's results.
    if (!pendingRun.current || taxes === null || status !== 'idle') return;
    pendingRun.current = false;
    if (ready) compare();
  });
  useEffect(() => {
    // After the render: the run sets the status, so not within the effect itself.
    const timer = window.setTimeout(() => {
      runLoaded();
    }, 0);
    return () => {
      window.clearTimeout(timer);
    };
  });
  const runStudy = () => {
    start('studying', async (request, next) => {
      const [one, many] = await Promise.all([
        runScenario(request),
        studyScenario({
          ...request,
          first_start: firstStart === '' ? null : firstStart,
          last_start: lastStart === '' ? null : lastStart,
          step_months: step,
          follow_rates: followRates,
          horizons_years: HORIZONS,
        }),
      ]);
      setEffect(await effectOf(request, one));
      setScenario(one);
      setStudy(many);
      setSimulation(null);
      setCrisis(null);
      setShown(next);
    });
  };
  const simulate = () => {
    // Below Settings › Planner's threshold of worlds: in the request, no progress or Cancel (DEF8).
    const background = inBackground(settings.runs, threshold);
    setWatched(background);
    const name = crisisName(settings, crises);
    start('simulating', async (request, next) => {
      const body = { ...request, ...toSimulation(settings, followRates) };
      const [one, many] = await Promise.all([
        runScenario(request),
        simulateScenario(body, background ? job.watch() : undefined, background),
      ]);
      // A crisis first: then the same worlds without it, to compare. Its failure keeps the run.
      const plain =
        body.stress === null
          ? null
          : await simulateScenario(
              { ...body, stress: null },
              background ? job.watch() : undefined,
              background,
            ).catch((cause: unknown) => {
              if (isStopped(cause)) throw cause;
              const reason = cause instanceof Error ? cause.message : 'the request failed';
              setError({ message: `Without the crisis: ${reason}` });
              return null;
            });
      setEffect(await effectOf(request, one));
      setScenario(one);
      setStudy(null);
      setSimulation(many);
      setCrisis(plain && { name, rows: compareCrisisRows(plain, many, next.names) });
      setShown(next);
      // The estimate goes into its fields, so unticking the box starts from it.
      const model = many.market;
      if (model?.estimated) {
        // The settings as they are now: they may have changed while the simulation ran.
        const { simulation: now } = usePlannerStore.getState().compare;
        setCompare({
          simulation: { ...now, mean: percentOf(model.mean), sd: percentOf(model.sd) },
        });
      }
    });
  };

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-compare"
      aria-labelledby="planner-tab-compare"
      hidden={hidden}
    >
      <form
        id="planner-compare"
        className={styles.form}
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          compare();
        }}
      >
        <h1 className={styles.title}>Planner: compare two options</h1>
        <Card title="The two options" className={styles.section}>
          <p className={styles.note}>
            {same
              ? 'Both options come from the Market and Apartment tabs as they are.'
              : 'Each option comes from its own Market and Apartment tabs.'}{' '}
            Both spend the same money on the same days: what one pays beyond the other, the other
            invests in its mix.
          </p>
          <PlannerLearn page="same-money">The same money rule</PlannerLearn>
          <div className={styles.grid}>
            {SLOTS.map((slot) =>
              CONTENTS.map(([part, name]) => (
                <label key={`${slot}:${part}`} className={styles.wide}>
                  <input
                    // The first box is where an error about the contents leads.
                    id={slot === 'a' && part === 'home' ? 'planner-compare-contents' : undefined}
                    type="checkbox"
                    checked={contents[slot][part]}
                    onChange={(event) => {
                      setContents(slot, { [part]: event.target.checked });
                    }}
                  />
                  Option {slot.toUpperCase()}: {name}
                </label>
              )),
            )}
            <PlannerField
              label="Forced sale discount %"
              unit="%"
              text="Forced sale discount"
              value={discount}
              max={100}
              onChange={(next) => {
                setCompare({ discount: next });
              }}
            />
          </div>
          <PlannerCompareSummary same={same} contents={contents} market={market} home={homes} />
        </Card>
        <Card title="What counts as better" className={styles.section}>
          <PlannerObjective compare />
        </Card>
        <Card title="History" className={styles.section}>
          <div className={styles.grid}>
            <label>
              First start
              <DateField
                label="First start"
                optional
                className={panel.control}
                value={firstStart}
                onChange={(day) => {
                  setCompare({ firstStart: day });
                }}
              />
            </label>
            <label>
              Last start
              <DateField
                label="Last start"
                optional
                className={panel.control}
                value={lastStart}
                onChange={(day) => {
                  setCompare({ lastStart: day });
                }}
              />
            </label>
            <label>
              A start every
              <select
                className={panel.control}
                value={step}
                onChange={(event) => {
                  setCompare({ step: Number(event.target.value) });
                }}
              >
                {STEPS.map((months) => (
                  <option key={months} value={months}>
                    {months === 1 ? 'Month' : `${months} months`}
                  </option>
                ))}
              </select>
            </label>
            <label className={styles.wide}>
              <input
                type="checkbox"
                checked={followRates}
                onChange={(event) => {
                  setCompare({ followRates: event.target.checked });
                }}
              />
              Move the tracks’ rates with the Bank of Israel rate of each start
            </label>
          </div>
          <p className={styles.note}>
            The plan starts on every month the data allows (empty dates: as far as it goes). The box
            needs historical rates in the Apartment tab.
          </p>
          <PlannerLearn page="overlapping-windows">Overlapping windows</PlannerLearn>
        </Card>
        <PlannerSimulationForm
          settings={settings}
          crises={crises}
          onChange={(simulation) => {
            setCompare({ simulation });
          }}
        />
        <PlannerScenarios onLoaded={loaded} />
        <div className={styles.actions}>
          <Button variant="primary" type="submit" disabled={status !== 'idle' || !ready}>
            {status === 'comparing' ? 'Comparing…' : 'Compare'}
          </Button>
          <Button disabled={status !== 'idle' || !ready} onClick={runStudy}>
            {status === 'studying' ? 'Running history…' : 'Run history'}
          </Button>
          <Button disabled={status !== 'idle' || !ready} onClick={simulate}>
            {status === 'simulating' ? 'Simulating…' : 'Simulate'}
          </Button>
          {status === 'simulating' && watched && (
            <PlannerProgress label="Simulate" progress={job.progress} onCancel={job.cancel} />
          )}
        </div>
      </form>
      <div className={styles.results} aria-live="polite" aria-busy={status !== 'idle'}>
        {error !== null && <PlannerError problem={error} />}
        {scenario === null && study === null && simulation === null && (
          <PlannerGuide
            answers="Two options side by side, spending the same money on the same days: an apartment, a market account, or both."
            steps={[
              'Set each option in the Market and the Apartment tabs.',
              'Choose what each option holds here, and the history or the worlds to try.',
              'Compare the plan as entered, Run history for every start the data allows, or Simulate many possible worlds.',
            ]}
            note="The numbers are a model, not advice."
          >
            <Button type="submit" form="planner-compare" disabled={status !== 'idle' || !ready}>
              Compare these options
            </Button>
          </PlannerGuide>
        )}
        {scenario !== null && (
          <PlannerScenario result={scenario} names={shown.names} rents={shown.rents} />
        )}
        {scenario !== null && effect !== null && (
          <PlannerScenarioEffect
            result={scenario}
            effect={effect}
            names={shown.names}
            without={shown.without}
          />
        )}
        {study !== null && <PlannerStudy result={study} names={shown.names} />}
        {simulation !== null && (
          <PlannerSimulation
            // Another objective has other measures: the Measure starts again on its default.
            key={simulation.objective.kind}
            result={simulation}
            names={shown.names}
            run={shown.run}
          />
        )}
        {simulation !== null && crisis !== null && (
          <PlannerCrisisEffect crisis={crisis.name} rows={crisis.rows} />
        )}
      </div>
    </div>
  );
}
