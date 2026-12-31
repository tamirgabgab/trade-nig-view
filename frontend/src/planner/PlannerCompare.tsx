import { useEffect, useEffectEvent, useRef, useState } from 'react';
import { isStopped } from '../api/jobs.ts';
import { useShallow } from 'zustand/react/shallow';

import {
  breakevenMap,
  runScenario,
  simulateCrises,
  simulateScenario,
  simulateWorld,
  studyScenario,
  studyWindow,
  type BreakevenMap,
  type PathResult,
  type ScenarioRequest,
  type ScenarioResult,
  type SimulateRequest,
  type SimulationResult,
  type StudyRequest,
  type StudyResult,
} from '../api/planner.ts';
import type { Schemas } from '../api/client.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { homesOf, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import {
  formsOf,
  linked,
  readPair,
  slotsOf,
  SLOTS,
  usePlannerStore,
  type PlannerForm,
  type Slot,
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
import { PlannerRanking } from './PlannerRanking.tsx';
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
import { PlannerRan } from './PlannerRan.tsx';
import { type Ran, ranWith, runOnCtrlEnter, useRequestSources } from './plannerRun.ts';
import { problemOf, type PlannerProblem } from './plannerProblem.tsx';
import { inBackground } from '../store/plannerSettings.ts';
import { PlannerConstant } from './PlannerConstant.tsx';
import { PlannerRunCharts } from './PlannerRunCharts.tsx';
import { datesIn } from '../components/calendar.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

type Status = 'idle' | 'comparing' | 'studying' | 'simulating';
/** The names of the options and the rents of their apartments, as a comparison ran. */
interface Shown {
  /** Every option's, A first. */
  names: string[];
  /** The pair whose pairwise studies ran (TY7). */
  pair: [Slot, Slot];
  rents: number[];
  /** What a rate and inflation scenario is compared with: the index chosen without it. */
  without: string;
  /** Counts the requests, so each simulation's chart starts fresh. */
  run: number;
  /** The requests that gave the results, with what Settings filled in (`asRan`): a clicked point
   *  and the map ask for the same plan, whatever the forms and Settings hold since (TY8, TY9). */
  bodies: {
    run: ScenarioRequest | null;
    study: StudyRequest | null;
    simulate: SimulateRequest | null;
  };
  /** Which button gave the results, and the request it sent (UI1). */
  kind: Exclude<Status, 'idle'>;
  ran: Ran | null;
}
/** A scatter's point whose paths are shown: its place, which scatter, and its name. */
interface Clicked {
  index: number;
  over: 'worlds' | 'starts';
  label: string;
  paths: PathResult['paths'];
}
const NO_BODIES: Shown['bodies'] = { run: null, study: null, simulate: null };
/** `body` as it ran: the inflation and the worlds its result says Settings filled in (DEF8). */
function asRan<T extends ScenarioRequest>(body: T, used: Schemas['Used'] | null | undefined): T {
  if (!used) return body;
  const worlds =
    'runs' in body ? { runs: used.runs, seed: used.seed, block_months: used.block_months } : {};
  return { ...body, inflation: used.inflation, ...worlds };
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
const COUNTS = ['two', 'three', 'four'];
/** The names of the pair a comparison ran, x first. */
const pairNames = ({ names, pair }: Shown): [string, string] => [
  names[SLOTS.indexOf(pair[0])] ?? '',
  names[SLOTS.indexOf(pair[1])] ?? '',
];
/** Requests kept for a pair run again (TY7): the last ones, enough for a session's pairs. */
const KEPT = 30;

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
  // An option that is the same as option A is read from A's forms.
  const same = usePlannerStore((s) => s.same);
  const count = usePlannerStore((s) => s.count);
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
    pair,
  } = usePlannerStore((s) => s.compare);
  const { setContents, setCompare } = usePlannerStore.getState();
  const { all } = useHomeTaxes();
  const taxes = all && linked(same, all);
  const slots = slotsOf(count);
  const counted = COUNTS[count - 2] ?? 'two';
  const allSame = slots.slice(1).every((slot) => same[slot]);
  const [status, setStatus] = useState<Status>('idle');
  // A Simulate below Settings' threshold runs in the request: nothing to show or cancel (DEF8).
  const [watched, setWatched] = useState(false);
  // A thousand worlds take seconds: in the background, with their progress (M8).
  const job = useJob('planner:compare', 'Compare', 'compare');
  const threshold = useSettingsStore((s) => s.planner.background_from_worlds);
  useRequestSources();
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
    pair: ['a', 'b'],
    rents: [],
    without: '',
    run: 0,
    bodies: NO_BODIES,
    kind: 'comparing',
    ran: null,
  });
  // A point clicked on a scatter: its paths in the worth chart, the latest click winning (TY8).
  const [clicked, setClicked] = useState<Clicked | null>(null);
  const [pickError, setPickError] = useState<PlannerProblem | null>(null);
  const latestPick = useRef(0);
  // The pair's breakeven map (TY9): its own job, beside the comparison's, kept by its request.
  const mapJob = useJob('planner:compare-map', 'Breakeven map', 'compare');
  const [map, setMap] = useState<{ key: string; result: BreakevenMap } | null>(null);
  const [drawing, setDrawing] = useState(false);
  const [mapError, setMapError] = useState<PlannerProblem | null>(null);

  const bought = slots.filter((slot) => contents[slot].home).map((slot) => homes[slot]);
  const request =
    taxes === null
      ? null
      : toScenario({ market, home: homes, taxes, contents, count, pair, discount, objective });
  // A pair already run comes back at once: each request's promise, by its body (TY7). A button
  // asks afresh (the data may have moved); only another pair reads what is kept.
  const cache = useRef(new Map<string, Promise<unknown>>());
  const once = <T,>(kind: string, body: unknown, run: () => Promise<T>): Promise<T> => {
    const key = `${kind}:${JSON.stringify(body)}`;
    const kept = cache.current.get(key) as Promise<T> | undefined;
    if (kept !== undefined) return kept;
    const made = run();
    cache.current.set(key, made);
    // A failed or cancelled request is asked again next time.
    made.catch(() => cache.current.delete(key));
    const oldest = cache.current.keys().next();
    if (cache.current.size > KEPT && !oldest.done) cache.current.delete(oldest.value);
    return made;
  };
  const afresh = (run: () => void) => {
    cache.current.clear();
    run();
  };
  const ready =
    request !== null && request.end !== '' && bought.every((h) => h.start !== '' && h.end !== '');
  const worlds = request === null ? null : { ...request, ...toSimulation(settings, followRates) };
  // The crisis is not part of what decides which crises can be played.
  const crises = useCrises(worlds && { ...worlds, stress: null }, simulateCrises, !hidden && ready);
  const studyOf = (from: ScenarioRequest) => ({
    ...from,
    first_start: firstStart === '' ? null : firstStart,
    last_start: lastStart === '' ? null : lastStart,
    step_months: step,
    follow_rates: followRates,
    horizons_years: HORIZONS,
  });
  const simulateOf = (from: ScenarioRequest) => ({
    ...from,
    ...toSimulation(settings, followRates),
  });
  /** The request a button sends, from the inputs as they are. */
  const sentBy = (kind: Shown['kind'], from: ScenarioRequest) =>
    kind === 'studying' ? studyOf(from) : kind === 'simulating' ? simulateOf(from) : from;
  /** No point's paths, and none still asked: new results, or Back. */
  const dropPick = () => {
    latestPick.current += 1;
    setClicked(null);
    setPickError(null);
  };
  const show = (next: Shown) => {
    dropPick();
    setShown(next);
  };
  const start = (
    next: Shown['kind'],
    work: (request: ScenarioRequest, next: Shown) => Promise<void>,
  ) => {
    if (!ready) return;
    setStatus(next);
    setError(null);
    setMapError(null);
    dropPick();
    work(request, {
      names: optionNames(contents, count),
      pair,
      // The pair's rents only: the breakeven is the pair's (an option outside it is no rent of theirs).
      rents: pair
        .filter((slot) => contents[slot].home && homes[slot].rent.mode !== 'none')
        .map((slot) => homes[slot].rent.monthly),
      without: withoutText(market.a.inflation),
      run: shown.run + 1,
      bodies: NO_BODIES,
      kind: next,
      ran: ranWith(sentBy(next, request)),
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
    once('effect', request, () => scenarioEffect(request, one)).catch((cause: unknown) => {
      const reason = cause instanceof Error ? cause.message : 'the request failed';
      setError({ message: `Without the rate path: ${reason}` });
      return null;
    });
  const compare = () => {
    start('comparing', async (request, next) => {
      const one = await once('run', request, () => runScenario(request));
      setEffect(await effectOf(request, one));
      setScenario(one);
      setStudy(null);
      setSimulation(null);
      setCrisis(null);
      show({ ...next, bodies: { ...NO_BODIES, run: asRan(request, one.used) } });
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
  const runStudy = () => {
    start('studying', async (request, next) => {
      const body = studyOf(request);
      const [one, many] = await Promise.all([
        once('run', request, () => runScenario(request)),
        once('study', body, () => studyScenario(body)),
      ]);
      setEffect(await effectOf(request, one));
      setScenario(one);
      setStudy(many);
      setSimulation(null);
      setCrisis(null);
      show({
        ...next,
        bodies: { ...NO_BODIES, run: asRan(request, one.used), study: asRan(body, many.used) },
      });
    });
  };
  const simulate = () => {
    // Below Settings › Planner's threshold of worlds: in the request, no progress or Cancel (DEF8).
    const background = inBackground(settings.runs, threshold);
    setWatched(background);
    const name = crisisName(settings, crises);
    start('simulating', async (request, next) => {
      const body = simulateOf(request);
      const [one, many] = await Promise.all([
        once('run', request, () => runScenario(request)),
        once('simulate', body, () =>
          simulateScenario(body, background ? job.watch() : undefined, background),
        ),
      ]);
      // A crisis first: then the same worlds without it, to compare. Its failure keeps the run.
      const plain =
        body.stress === null
          ? null
          : await once('simulate', { ...body, stress: null }, () =>
              simulateScenario(
                { ...body, stress: null },
                background ? job.watch() : undefined,
                background,
              ),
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
      setCrisis(plain && { name, rows: compareCrisisRows(plain, many, pairNames(next)) });
      show({
        ...next,
        bodies: { ...NO_BODIES, run: asRan(request, one.used), simulate: asRan(body, many.used) },
      });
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
  /** A point's paths, asked once per body; a later click wins over an earlier one still asked. */
  const follow = (
    index: number,
    over: Clicked['over'],
    label: string,
    ask: Promise<PathResult>,
  ) => {
    latestPick.current += 1;
    const ticket = latestPick.current;
    setPickError(null);
    ask
      .then((found) => {
        if (ticket === latestPick.current) setClicked({ index, over, label, paths: found.paths });
      })
      .catch((cause: unknown) => {
        if (ticket === latestPick.current) setPickError(problemOf(cause));
      });
  };
  const pickWorld = (index: number) => {
    const body = shown.bodies.simulate;
    if (body === null) return;
    const world = { ...body, index };
    follow(
      index,
      'worlds',
      `World ${String(index + 1)}`,
      once('world', world, () => simulateWorld(world)),
    );
  };
  const pickStart = (index: number) => {
    const body = shown.bodies.study;
    const start = study?.windows[index]?.start;
    if (body === null || start === undefined) return;
    const window = { ...body, start };
    follow(
      index,
      'starts',
      `The start of ${datesIn(start)}`,
      once('window', window, () => studyWindow(window)),
    );
  };
  useEffect(() => {
    if (clicked !== null)
      document.getElementById('planner-compare-worth')?.scrollIntoView({ block: 'start' });
  }, [clicked]);
  const drawMap = () => {
    const body = shown.bodies.run;
    if (body === null) return;
    const key = JSON.stringify(body);
    setDrawing(true);
    setMapError(null);
    // Not through start(): a failed map leaves the comparison on screen.
    once('map', body, () => breakevenMap(body, mapJob.watch()))
      .then((result) => {
        mapJob.finish(true);
        setMap({ key, result });
      })
      .catch((cause: unknown) => {
        mapJob.finish(false);
        if (!isStopped(cause)) setMapError(problemOf(cause));
      })
      .finally(() => {
        setDrawing(false);
      });
  };
  // Only the map of the plan on screen: another pair's waits in the cache for its own.
  const shownMap =
    map !== null && shown.bodies.run !== null && map.key === JSON.stringify(shown.bodies.run)
      ? map.result
      : null;
  const pairPlaces = shown.pair.map((slot) => SLOTS.indexOf(slot)) as [number, number];
  // Another pair runs what is on screen again for it, once the store holds the pair (TY7).
  const pendingPair = useRef(false);
  const runPair = useEffectEvent(() => {
    if (!pendingPair.current || taxes === null || status !== 'idle') return;
    pendingPair.current = false;
    if (!ready) return;
    if (simulation !== null) simulate();
    else if (study !== null) runStudy();
    else if (scenario !== null) compare();
  });
  useEffect(() => {
    // After the render: the run sets the status, so not within the effect itself.
    const timer = window.setTimeout(() => {
      runLoaded();
      runPair();
    }, 0);
    return () => {
      window.clearTimeout(timer);
    };
  });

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
        onKeyDown={runOnCtrlEnter}
        onSubmit={(event) => {
          event.preventDefault();
          afresh(compare);
        }}
      >
        <h1 className={styles.title}>Planner: compare {counted} options</h1>
        <Card title={`The ${counted} options`} className={styles.section}>
          <p className={styles.note}>
            {allSame
              ? `${count === 2 ? 'Both options come' : 'Every option comes'} from the Market and Apartment tabs as they are.`
              : 'Each option comes from its own Market and Apartment tabs.'}{' '}
            {count === 2
              ? 'Both spend the same money on the same days: what one pays beyond the other, the other invests in its mix.'
              : 'All spend the same money on the same days: what one pays below the one that pays most, it invests in its mix.'}
          </p>
          <PlannerLearn page="same-money">The same money rule</PlannerLearn>
          <div className={styles.grid}>
            {slots.map((slot) =>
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
          {count > 2 && (
            <>
              <label>
                Pair to study
                <select
                  className={panel.control}
                  value={pair.join('-')}
                  disabled={status !== 'idle'}
                  onChange={(event) => {
                    setCompare({ pair: readPair(event.target.value.split('-'), count) });
                    // What is on screen runs again for the new pair.
                    pendingPair.current =
                      scenario !== null || study !== null || simulation !== null;
                  }}
                >
                  {slots.flatMap((p, i) =>
                    slots.slice(i + 1).map((q) => (
                      <option key={p + q} value={`${p}-${q}`}>
                        Options {p.toUpperCase()} and {q.toUpperCase()}
                      </option>
                    )),
                  )}
                </select>
              </label>
              <p className={styles.note}>
                Every option is ranked; the pair’s results (the cards, the breakeven, the lead, the
                regret, the tornado) compare these two. On the same money as every option: A and B
                among more options are not A and B alone.
              </p>
            </>
          )}
          <PlannerCompareSummary
            same={same}
            count={count}
            pair={pair}
            contents={contents}
            market={market}
            home={homes}
          />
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
          <Button
            disabled={status !== 'idle' || !ready}
            onClick={() => {
              afresh(runStudy);
            }}
          >
            {status === 'studying' ? 'Running history…' : 'Run history'}
          </Button>
          <Button
            disabled={status !== 'idle' || !ready}
            onClick={() => {
              afresh(simulate);
            }}
          >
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
        <PlannerRan
          ran={scenario === null ? null : shown.ran}
          now={() => request && sentBy(shown.kind, request)}
          running={status !== 'idle'}
          ready={ready}
          onAgain={() => {
            afresh({ comparing: compare, studying: runStudy, simulating: simulate }[shown.kind]);
          }}
        >
          {scenario !== null && shown.names.length > 2 && (
            <PlannerRanking names={shown.names} kind={scenario.objective.kind} run={scenario} />
          )}
          {scenario !== null && (
            <PlannerScenario
              result={scenario}
              names={pairNames(shown)}
              rents={shown.rents}
              clicked={
                clicked && {
                  label: clicked.label,
                  paths: clicked.paths,
                  onBack: dropPick,
                }
              }
            />
          )}
          {scenario !== null && effect !== null && (
            <PlannerScenarioEffect
              result={scenario}
              effect={effect}
              names={pairNames(shown)}
              without={shown.without}
            />
          )}
          {scenario !== null && (
            <PlannerRunCharts
              result={scenario}
              options={shown.names}
              names={pairNames(shown)}
              map={{ result: shownMap, drawing, error: mapError, progress: mapJob.progress }}
              onDraw={drawMap}
              onCancel={mapJob.cancel}
            />
          )}
          {/* One apartment against the market: the only pair the constant-rate model has. */}
          {scenario !== null &&
            shown.bodies.run !== null &&
            (scenario.x.home === null) !== (scenario.y.home === null) && (
              <PlannerConstant
                key={JSON.stringify(shown.bodies.run)}
                request={shown.bodies.run}
                names={pairNames(shown)}
              />
            )}
          {study !== null && (
            <PlannerStudy
              // As the simulation: another objective has other measures.
              key={study.summary.objective.kind}
              result={study}
              names={pairNames(shown)}
              options={shown.names}
              pair={pairPlaces}
              run={shown.run}
              pick={{
                picked: clicked?.over === 'starts' ? clicked.index : null,
                error: pickError,
                onPick: pickStart,
              }}
            />
          )}
          {simulation !== null && (
            <PlannerSimulation
              // Another objective has other measures: the Measure starts again on its default.
              key={simulation.objective.kind}
              result={simulation}
              names={pairNames(shown)}
              options={shown.names}
              pair={pairPlaces}
              run={shown.run}
              pick={{
                picked: clicked?.over === 'worlds' ? clicked.index : null,
                error: pickError,
                onPick: pickWorld,
              }}
            />
          )}
          {simulation !== null && crisis !== null && (
            <PlannerCrisisEffect crisis={crisis.name} rows={crisis.rows} />
          )}
        </PlannerRan>
      </div>
    </div>
  );
}
