import { PlannerPortfolioStart } from './PlannerPortfolioStart.tsx';
import { useState } from 'react';

import {
  runModelRisk,
  runWithdraw,
  runWithdrawRetireSimulate,
  runWithdrawRetireStudy,
  runWithdrawSimulate,
  runWithdrawStudy,
  withdrawCrises,
  type ModelRisk,
  type WithdrawManyResult,
  type WithdrawResult,
} from '../api/planner.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { partnerOf, usePlannerStore, type Slot } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerCapitalBought } from './PlannerCapitalBought.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { PlannerSlot } from './PlannerSlot.tsx';
import { PlannerWithdrawBeside, type BesidePlan } from './PlannerWithdrawBeside.tsx';
import { PlannerWithdrawHome } from './PlannerWithdrawHome.tsx';
import { PlannerWithdrawMany } from './PlannerWithdrawMany.tsx';
import { PlannerWithdrawManyForm } from './PlannerWithdrawManyForm.tsx';
import { PlannerWithdrawModelRisk } from './PlannerWithdrawModelRisk.tsx';
import { PlannerWithdrawNeeds } from './PlannerWithdrawNeeds.tsx';
import { PlannerWithdrawResults } from './PlannerWithdrawResults.tsx';
import { PlannerWithdrawRetire } from './PlannerWithdrawRetire.tsx';
import { PlannerProgress } from './PlannerProgress.tsx';
import { PlannerRan } from './PlannerRan.tsx';
import { type Ran, ranWith, runOnCtrlEnter, useRequestSources } from './plannerRun.ts';
import { PlannerTrackButton } from './PlannerTrackButton.tsx';
import { useJob } from './useJob.ts';
import { isStopped } from '../api/jobs.ts';
import {
  CAPITAL_BOUGHT,
  mixLabel,
  ruleLabel,
  toModelRisk,
  toWithdraw,
  toWithdrawRetire,
  toWithdrawSimulate,
  toWithdrawStudy,
} from './withdraw.ts';
import { DateField } from '../components/DateField.tsx';
import { PlannerError } from './PlannerError.tsx';
import { PlannerGuide } from './PlannerGuide.tsx';
import {
  PROBLEM_FIELDS,
  fieldError,
  fieldProblem,
  problemOf,
  type PlannerProblem,
} from './plannerProblem.tsx';
import { datesIn } from '../components/calendar.ts';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';
import { PlannerObjective } from './PlannerObjective.tsx';
import { inBackground } from '../store/plannerSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { withdrawCrisisRows, type CrisisRow } from './crisisRows.ts';
import { PlannerCrisisEffect } from './PlannerCrisisEffect.tsx';
import { crisisName, useCrises } from './worlds.ts';

const RETURNS = [
  ['mix', 'The Market tab’s mix'],
  ['assumed', 'An assumed yearly return'],
] as const;
const SOURCES = [
  ['capital', 'A capital I enter'],
  ['plan', 'What the Market tab’s plan accumulated'],
] as const;
const RULES = [
  ['fixed', 'A fixed amount'],
  ['percent', 'A percent of the account'],
  ['target', 'What is above a target balance'],
  ['guardrails', 'Guardrails (Guyton-Klinger)'],
  ['vpw', 'Variable percentage (VPW)'],
  ['dynamic', 'A percent with a floor and a ceiling'],
] as const;
const NOTES = {
  fixed:
    'The amount is net of the tax and the costs, in shekels of the first day; the first is a month after the start.',
  percent:
    'A twelfth of the percent is sold every month, the first a month after the start. The withdrawals alone never empty the account; a fee larger than what is left can.',
  target:
    'Once a year (or every month) a twelfth of what the account holds above the target becomes the month’s amount, between the least and the most. Below the target a least under 0 asks for money from outside, an injection, up to the cap; a month that asks more, or ends below the floor, fails the plan. A target of 0 is the first day’s value; a most of 0 is none.',
  guardrails:
    'The first year takes the rate of the first day’s value, a twelfth a month, then rises with the CPI. Once a year, when the amount over the account is above the rate by more than the rail it is cut, and below it by more than the rail it is raised; after a year that lost, an amount above the rate does not rise with the CPI. No cut in the last years protected.',
  vpw: 'Once a year the account, in shekels of the first day, is shared out over the plan’s years left as an annuity at the assumed real return that leaves the bequest at the end; the amount is held for the year. The rule never empties the account early.',
  dynamic:
    'A twelfth of the percent of the account a month, but its amount in shekels of the first day rises or falls by at most the ceiling or the floor a year from the month before.',
} as const;

/**
 * The planner's withdrawals: a starting capital, money taken every month by a rule, and what
 * is left (POST /api/planner/withdraw). The account is the Market tab's, or grows by an assumed
 * yearly return; its fees and taxes are the Market tab's either way.
 */
export function PlannerWithdraw({ hidden }: { hidden: boolean }) {
  const settings = usePlannerStore((s) => s.withdraw);
  const form = usePlannerStore((s) => s.form);
  // The other option's settings and mix, for the two plans side by side.
  const otherSettings = usePlannerStore((s) => s.withdrawOther);
  const otherForm = usePlannerStore((s) => s.other);
  // While the option beside the one on screen (A, or B beside A) is built from its forms, one plan.
  const same = usePlannerStore((s) => s.same[partnerOf(s.slot)]);
  const slot = usePlannerStore((s) => s.slot);
  const set = usePlannerStore((s) => s.setWithdraw);
  const objective = usePlannerStore((s) => s.compare.objective);
  const [status, setStatus] = useState<'idle' | 'running' | 'studying' | 'simulating'>('idle');
  // A Simulate below Settings' threshold runs in the request: nothing to show or cancel (DEF8).
  const [watched, setWatched] = useState(false);
  const running = status !== 'idle';
  // Both phases run for seconds: in the background, with their progress (M8).
  const job = useJob('planner:withdraw', 'Withdraw', 'withdraw');
  const threshold = useSettingsStore((s) => s.planner.background_from_worlds);
  useRequestSources();
  // What was run, with the rule it was run under: a later edit must not relabel it. One study
  // at a time beside the plan: the starts of history, or simulated worlds.
  const [shown, setShown] = useState<{
    /** The plan from the start entered, or why it cannot run on its own (a study still can). */
    result: WithdrawResult | string;
    many: WithdrawManyResult | null;
    rule: typeof settings.rule;
    home: boolean;
    /** Both options, A first, when each has settings of its own; `option` names the one shown. */
    beside: BesidePlan[] | null;
    /** The option on screen when it ran: its results stay while the other one is shown. */
    slot: Slot;
    /** Both phases (M6): the run and its inputs, to run again with each vehicle's sustainable amount. */
    retired: {
      kind: 'studying' | 'simulating';
      settings: typeof settings;
      form: typeof form;
    } | null;
    /** A crisis first: the same worlds without it beside them, and the crisis's name. */
    crisis: { name: string; rows: CrisisRow[] } | null;
    /** Which button gave the results, and the requests it sent (UI1). */
    kind: 'running' | 'studying' | 'simulating';
    ran: Ran;
  } | null>(null);
  // The error, with the inputs it was for (the Market tab's too, for a plan run from it): an
  // edit or the other option clears it.
  const [failed, setFailed] = useState<{
    problem: PlannerProblem;
    settings: typeof settings;
    form: typeof form;
  } | null>(null);
  const error = failed?.settings === settings && failed.form === form ? failed.problem : null;
  const apply = (field: string, day: string) => {
    if (field === 'withdraw_start') set({ start: day });
  };
  const [startId] = PROBLEM_FIELDS['withdraw_start'] ?? [];
  const startProblem = fieldProblem(error, 'withdraw_start', apply);

  // From the Market tab's plan: the capital, its cost and the first day follow from it.
  const fromPlan = settings.source === 'plan';
  const base = form.taxes.base === 'nominal' ? 'nominal' : 'linked';
  const assumed = !fromPlan && settings.returns === 'assumed';
  const fixed = settings.rule === 'fixed';
  const target = settings.rule === 'target';
  const guardrails = settings.rule === 'guardrails';
  // Both phases on every realization: from the Market tab's plan only.
  const retire = fromPlan && settings.retire.on;
  // Two phases hold no apartment: every run leaves it out, so the plan and its study match.
  const planned = retire ? { ...settings, home: { ...settings.home, include: false } } : settings;
  const ready = (fromPlan ? form.end : settings.start) !== '';
  const setRetire = (changes: Partial<typeof settings.retire>) => {
    set({ retire: { ...settings.retire, ...changes } });
  };
  // The crises this plan's worlds can play first (both phases play none).
  const worlds = toWithdrawSimulate(settings, form, objective);
  const crises = useCrises(
    retire ? null : { ...worlds, stress: null },
    withdrawCrises,
    !hidden && ready,
  );
  // Model risk (TY11): the plan on each ticked method, in the background; its table and its
  // error stay only while the inputs are the ones it ran with.
  const riskJob = useJob('planner:withdraw-risk', 'Model risk', 'withdraw');
  const riskRequest = toModelRisk(settings, form, objective);
  const riskKey = JSON.stringify(riskRequest);
  const [risk, setRisk] = useState<{ key: string; result: ModelRisk } | null>(null);
  const [riskFailed, setRiskFailed] = useState<{ key: string; problem: PlannerProblem } | null>(
    null,
  );
  const [riskRunning, setRiskRunning] = useState(false);
  const shownRisk = risk?.key === riskKey ? risk.result : null;
  const runRisk = () => {
    const key = riskKey;
    setRiskRunning(true);
    setRiskFailed(null);
    runModelRisk(riskRequest, riskJob.watch())
      .then((result) => {
        riskJob.finish(true);
        setRisk({ key, result });
      })
      .catch((cause: unknown) => {
        riskJob.finish(false);
        if (!isStopped(cause)) setRiskFailed({ key, problem: problemOf(cause) });
      })
      .finally(() => {
        setRiskRunning(false);
      });
  };
  /** The requests a button sends, from the inputs as they are. */
  const sentBy = (kind: 'running' | 'studying' | 'simulating') => [
    toWithdraw(planned, form, objective),
    same ? null : toWithdraw(otherSettings, otherForm, objective),
    kind === 'running'
      ? null
      : retire
        ? toWithdrawRetire(planned, form, false, objective)
        : kind === 'studying'
          ? toWithdrawStudy(settings, form, objective)
          : worlds,
  ];
  const start = (
    next: 'running' | 'studying' | 'simulating',
    many: Promise<WithdrawManyResult | null>,
    crisis: Promise<{ name: string; rows: CrisisRow[] } | null> = Promise.resolve(null),
  ) => {
    if (!ready) return;
    setStatus(next);
    setFailed(null);
    const ran = ranWith(sentBy(next), slot);
    // The plan itself is run with every study, so the two always belong together. A study
    // stands without it: worlds for a plan that ends after the mix's last bar, say.
    const reason = (cause: unknown) =>
      cause instanceof Error ? cause.message : 'The request failed';
    // The plan's own error is kept whole: it may name its input and a fix (ADR 0081).
    let ownCause: unknown = null;
    const own = runWithdraw(toWithdraw(planned, form, objective)).catch((cause: unknown) => {
      ownCause = cause;
      return reason(cause);
    });
    const other = same
      ? null
      : runWithdraw(toWithdraw(otherSettings, otherForm, objective)).catch(reason);
    Promise.all([own, many, other, crisis])
      .then(([result, more, aside, stressed]) => {
        // Nothing ran: the plan failed, there was no study, and the other option has no result.
        if (typeof result === 'string' && more === null && typeof (aside ?? '') === 'string') {
          throw ownCause instanceof Error ? ownCause : new Error(result);
        }
        const mine = { label: ruleLabel(settings), result };
        const theirs = aside === null ? null : { label: ruleLabel(otherSettings), result: aside };
        setShown({
          result,
          many: more,
          rule: settings.rule,
          home: planned.home.include,
          // Option A first, whichever of the two is on screen.
          beside:
            theirs === null
              ? null
              : (slot === 'a' ? [mine, theirs] : [theirs, mine]).map((plan, index) => ({
                  ...plan,
                  label: `${index === 0 ? 'A' : (slot === 'a' ? 'b' : slot).toUpperCase()}: ${plan.label}`,
                })),
          slot,
          retired:
            retire && (next === 'studying' || next === 'simulating')
              ? { kind: next, settings, form }
              : null,
          crisis: stressed,
          kind: next,
          ran,
        });
        job.finish(true);
      })
      .catch((cause: unknown) => {
        job.finish(false);
        // Cancelled: the results on screen stay.
        if (isStopped(cause)) return;
        setFailed({ problem: problemOf(cause), settings, form });
        // Never an error above the results of an earlier, different plan.
        setShown(null);
      })
      .finally(() => {
        setStatus('idle');
      });
  };
  const run = () => {
    start('running', Promise.resolve(null));
  };
  // Every start of history, or simulated worlds; with both phases when the box is ticked.
  const study = (vehicles = false) => {
    start(
      'studying',
      retire
        ? runWithdrawRetireStudy(toWithdrawRetire(planned, form, vehicles, objective), job.watch())
        : runWithdrawStudy(toWithdrawStudy(settings, form, objective)),
    );
  };
  const simulate = (vehicles = false) => {
    // Below Settings › Planner's threshold of worlds: in the request, no progress or Cancel (DEF8).
    const background = inBackground(planned.retire.runs, threshold);
    setWatched(background);
    if (retire) {
      start(
        'simulating',
        runWithdrawRetireSimulate(
          toWithdrawRetire(planned, form, vehicles, objective),
          background ? job.watch() : undefined,
          background,
        ),
      );
      return;
    }
    const many = runWithdrawSimulate(worlds);
    // A crisis first: then the same worlds without it, to compare; its failure keeps the run.
    const name = crisisName(settings.many, crises);
    const crisis =
      worlds.stress === null
        ? undefined
        : many
            .then(async (stressed) => ({
              name,
              rows: withdrawCrisisRows(
                await runWithdrawSimulate({ ...worlds, stress: null }),
                stressed,
              ),
            }))
            .catch((cause: unknown) => {
              const reason = cause instanceof Error ? cause.message : 'the request failed';
              setFailed({ problem: { message: `Without the crisis: ${reason}` }, settings, form });
              return null;
            });
    start('simulating', many, crisis);
  };
  // While the two options are apart, results name the option they were run for.
  const option = shown === null || same ? undefined : `Option ${shown.slot.toUpperCase()}`;
  const whose = same
    ? 'the Market tab’s mix'
    : `option ${slot.toUpperCase()}’s mix (the one on screen)`;

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-withdraw"
      aria-labelledby="planner-tab-withdraw"
      hidden={hidden}
    >
      <form
        id="planner-withdraw"
        className={styles.form}
        // The number fields check their own range; the browser's step check would block Run.
        noValidate
        onKeyDown={runOnCtrlEnter}
        onSubmit={(event) => {
          event.preventDefault();
          run();
        }}
      >
        <h1 className={styles.title}>Planner: withdrawals</h1>
        <PlannerSlot />
        <Card title="The account" className={styles.section}>
          <div className={styles.grid}>
            <PlannerSelect
              className={styles.wide}
              label="The account is"
              value={settings.source}
              options={SOURCES}
              onChange={(source) => {
                set({ source });
              }}
            />
          </div>
          {fromPlan && (
            <p className={styles.note}>
              The withdrawals start on {datesIn(form.end)}, the day the Market tab’s plan ends; its
              deposits ({mixLabel(form)}) are the lots, oldest sold first.
            </p>
          )}
          {fromPlan && (
            <PlannerWithdrawRetire
              retire={settings.retire}
              set={setRetire}
              end={form.end}
              years={settings.years}
              setYears={(years) => {
                set({ years });
              }}
              base={base}
            />
          )}
          {!fromPlan && (
            <>
              <PlannerPortfolioStart target="withdraw" />
              <div className={styles.grid}>
                <PlannerField
                  label="Starting capital ₪"
                  unit="₪"
                  text="Starting capital"
                  kind="money"
                  value={settings.capital}
                  // Zero is a plan only with an apartment; the arrows step from a round minimum.
                  min={0}
                  step={10_000}
                  onChange={(capital) => {
                    set({ capital });
                  }}
                />
                <PlannerField
                  label="Cost share %"
                  unit="%"
                  text="Cost share"
                  value={settings.costShare}
                  max={100}
                  step={5}
                  onChange={(costShare) => {
                    set({ costShare });
                  }}
                />
                <PlannerCapitalBought
                  value={settings.bought}
                  onChange={(bought) => {
                    set({ bought });
                  }}
                />
                <PlannerSelect
                  label="The account grows by"
                  value={settings.returns}
                  options={RETURNS}
                  onChange={(returns) => {
                    set({ returns });
                  }}
                />
                {assumed && (
                  <PlannerField
                    label="Yearly return %"
                    unit="%"
                    text="Yearly return"
                    value={settings.yearly}
                    min={-50}
                    max={100}
                    step={0.5}
                    onChange={(yearly) => {
                      set({ yearly });
                    }}
                  />
                )}
              </div>
              <p className={styles.note}>
                {assumed
                  ? 'The account grows by the assumed return, with the Market tab’s fees and taxes; its mix is not used.'
                  : `Runs ${whose}: ${mixLabel(form)}, with its fees and taxes.`}{' '}
                The cost share is the part of the capital that was paid for it.{' '}
                {CAPITAL_BOUGHT[base]}
              </p>
            </>
          )}
          <PlannerLearn page="cost-basis">The cost of what is sold</PlannerLearn>
        </Card>
        {/* Two phases hold no apartment: hidden, and kept as it was for when the box is unticked. */}
        <div hidden={retire}>
          <PlannerWithdrawHome
            // Another option on screen starts the section again: open when that one has an apartment.
            key={slot}
            home={settings.home}
            set={(changes) => {
              set({ home: { ...settings.home, ...changes } });
            }}
          />
        </div>
        <Card title="The withdrawals" className={styles.section}>
          <div className={styles.grid}>
            {!fromPlan && (
              <label>
                Starts on
                <DateField
                  id={startId}
                  describedBy={startProblem === null ? undefined : `${startId ?? ''}-error`}
                  label="Starts on"
                  className={panel.control}
                  value={settings.start}
                  onChange={(day) => {
                    set({ start: day });
                  }}
                />
                {fieldError(startId, startProblem)}
              </label>
            )}
            <PlannerField
              id={PROBLEM_FIELDS['withdraw_years']?.[0]}
              problem={fieldProblem(error, 'withdraw_years', apply)}
              label="Years"
              value={settings.years}
              min={1}
              max={100}
              step={1}
              onChange={(years) => {
                set({ years });
              }}
            />
            <PlannerSelect
              className={styles.wide}
              label="Withdrawal rule"
              value={settings.rule}
              options={RULES}
              onChange={(rule) => {
                set({ rule });
              }}
            />
            {target && (
              <>
                <PlannerField
                  label="Target balance ₪"
                  unit="₪"
                  text="Target balance"
                  kind="money"
                  value={settings.target}
                  step={10_000}
                  onChange={(value) => {
                    set({ target: value });
                  }}
                />
                <PlannerField
                  label="Least ₪ a month"
                  unit="₪"
                  text="Least, a month"
                  kind="money"
                  value={settings.least}
                  min={-1e9}
                  max={1e9}
                  step={500}
                  onChange={(least) => {
                    set({ least });
                  }}
                />
                <PlannerField
                  label="Most ₪ a month"
                  unit="₪"
                  text="Most, a month"
                  kind="money"
                  value={settings.most}
                  max={1e9}
                  step={500}
                  onChange={(most) => {
                    set({ most });
                  }}
                />
                <PlannerField
                  label="Injection cap ₪ a month"
                  unit="₪"
                  text="Injection cap, a month"
                  kind="money"
                  value={settings.cap}
                  max={1e9}
                  step={500}
                  onChange={(cap) => {
                    set({ cap });
                  }}
                />
                <PlannerField
                  label="Floor ₪"
                  unit="₪"
                  text="Floor"
                  kind="money"
                  value={settings.floor}
                  step={10_000}
                  onChange={(value) => {
                    set({ floor: value });
                  }}
                />
                <label>
                  <input
                    type="checkbox"
                    checked={settings.indexed}
                    onChange={(event) => {
                      set({ indexed: event.target.checked });
                    }}
                  />
                  Rises with the CPI
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={settings.monthly}
                    onChange={(event) => {
                      set({ monthly: event.target.checked });
                    }}
                  />
                  Decide every month
                </label>
              </>
            )}
            {fixed && (
              <>
                <PlannerField
                  label="Amount ₪ a month, net"
                  unit="₪"
                  text="Amount, a month, net"
                  kind="money"
                  value={settings.amount}
                  min={500}
                  step={500}
                  onChange={(amount) => {
                    set({ amount });
                  }}
                />
                <label>
                  <input
                    type="checkbox"
                    checked={settings.indexed}
                    onChange={(event) => {
                      set({ indexed: event.target.checked });
                    }}
                  />
                  Rises with the CPI
                </label>
              </>
            )}
            {guardrails && (
              <>
                <PlannerField
                  label="Initial rate % a year"
                  unit="%"
                  text="Initial rate, a year"
                  value={settings.rate}
                  min={0.5}
                  max={100}
                  step={0.5}
                  onChange={(rate) => {
                    set({ rate });
                  }}
                />
                <PlannerField
                  label="Rails ± %"
                  unit="%"
                  text="Rails ±"
                  value={settings.rail}
                  max={1000}
                  step={5}
                  onChange={(rail) => {
                    set({ rail });
                  }}
                />
                <PlannerField
                  label="Cut or raise %"
                  unit="%"
                  text="Cut or raise"
                  value={settings.step}
                  max={99}
                  step={1}
                  onChange={(step) => {
                    set({ step });
                  }}
                />
                <PlannerField
                  label="No cut in the last years"
                  value={settings.protect}
                  max={100}
                  step={1}
                  onChange={(protect) => {
                    set({ protect });
                  }}
                />
                <label>
                  <input
                    type="checkbox"
                    checked={settings.skip}
                    onChange={(event) => {
                      set({ skip: event.target.checked });
                    }}
                  />
                  No CPI rise after a year that lost
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={settings.indexed}
                    onChange={(event) => {
                      set({ indexed: event.target.checked });
                    }}
                  />
                  Rises with the CPI
                </label>
              </>
            )}
            {settings.rule === 'vpw' && (
              <>
                <PlannerField
                  label="Real return % a year"
                  unit="%"
                  text="Real return, a year"
                  value={settings.realReturn}
                  min={-50}
                  max={100}
                  step={0.5}
                  onChange={(realReturn) => {
                    set({ realReturn });
                  }}
                />
                <PlannerField
                  label="Bequest ₪"
                  unit="₪"
                  text="Bequest"
                  kind="money"
                  value={settings.bequest}
                  max={1e9}
                  step={10_000}
                  onChange={(bequest) => {
                    set({ bequest });
                  }}
                />
              </>
            )}
            {settings.rule === 'dynamic' && (
              <>
                <PlannerField
                  label="Ceiling: rises at most % a year"
                  unit="%"
                  text="Ceiling: rises at most, a year"
                  value={settings.rise}
                  max={1000}
                  step={0.5}
                  onChange={(rise) => {
                    set({ rise });
                  }}
                />
                <PlannerField
                  label="Floor: falls at most % a year"
                  unit="%"
                  text="Floor: falls at most, a year"
                  value={settings.fall}
                  max={100}
                  step={0.5}
                  onChange={(fall) => {
                    set({ fall });
                  }}
                />
              </>
            )}
            {(settings.rule === 'percent' || settings.rule === 'dynamic') && (
              <PlannerField
                label="Sold % a year"
                unit="%"
                text="Sold, a year"
                value={settings.percent}
                min={0.5}
                max={1200}
                step={0.5}
                onChange={(percent) => {
                  set({ percent });
                }}
              />
            )}
          </div>
          <p className={styles.note}>{NOTES[settings.rule]}</p>
          <PlannerLearn page="withdrawals">
            Withdrawals: what is left, and for how long
          </PlannerLearn>
        </Card>
        <PlannerWithdrawManyForm
          many={settings.many}
          set={(changes) => {
            set({ many: { ...settings.many, ...changes } });
          }}
          capital={!fromPlan}
          assumed={assumed}
          retire={retire ? settings.retire : undefined}
          setRetire={setRetire}
          crises={crises}
        />
        <PlannerWithdrawNeeds
          needs={settings.needs}
          set={(changes) => {
            set({ needs: { ...settings.needs, ...changes } });
          }}
          birth={settings.retire.birth}
          setBirth={(birth) => {
            setRetire({ birth });
          }}
          start={fromPlan ? form.end : settings.start}
        />
        <Card title="What counts as better" className={styles.section}>
          <PlannerObjective compare={false} />
        </Card>
        <div className={styles.actions}>
          <Button variant="primary" type="submit" disabled={running || !ready}>
            {status === 'running' ? 'Running…' : 'Run'}
          </Button>
          <Button
            disabled={running || !ready}
            onClick={() => {
              study();
            }}
          >
            {status === 'studying' ? 'Running history…' : 'Run history'}
          </Button>
          <Button
            disabled={running || !ready}
            onClick={() => {
              simulate();
            }}
          >
            {status === 'simulating' ? 'Simulating…' : 'Simulate'}
          </Button>
          {!retire && (
            <Button
              disabled={riskRunning || !ready || riskRequest.methods?.length === 0}
              onClick={runRisk}
            >
              {riskRunning ? 'Running model risk…' : 'Model risk'}
            </Button>
          )}
          <PlannerTrackButton request={worlds} disabled={running || !ready} />
          {retire && (status === 'studying' || (status === 'simulating' && watched)) && (
            <PlannerProgress
              label={status === 'studying' ? 'Run history' : 'Simulate'}
              progress={job.progress}
              onCancel={job.cancel}
            />
          )}
          {riskRunning && (
            <PlannerProgress
              label="Model risk"
              progress={riskJob.progress}
              onCancel={riskJob.cancel}
            />
          )}
        </div>
      </form>
      <div className={styles.results} aria-live="polite" aria-busy={running}>
        {error !== null && (
          <PlannerError
            // From the plan, the first day has no input here: the message alone.
            problem={
              fromPlan && error.field === 'withdraw_start' ? { message: error.message } : error
            }
            shown={['withdraw_start', 'withdraw_years']}
          />
        )}
        {riskFailed?.key === riskKey && <PlannerError problem={riskFailed.problem} />}
        {shownRisk !== null && <PlannerWithdrawModelRisk result={shownRisk} />}
        {shown === null && shownRisk === null && (
          <PlannerGuide
            answers="How long a fixed monthly amount lasts, or what a percent of the account pays, with the tax between its two bounds."
            steps={[
              'Choose the account: the Market tab’s plan, or a capital of its own.',
              'Set the start, the years and the withdrawal rule.',
              'Run the plan as entered, Run history for every start the data allows, or Simulate many possible worlds.',
            ]}
          >
            <Button type="submit" form="planner-withdraw" disabled={running || !ready}>
              Run with these inputs
            </Button>
          </PlannerGuide>
        )}
        <PlannerRan
          ran={shown?.ran ?? null}
          now={() => sentBy(shown?.kind ?? 'running')}
          running={running}
          ready={ready}
          onAgain={() => {
            ({ running: run, studying: study, simulating: simulate })[shown?.kind ?? 'running']();
          }}
        >
          {/* The study a button ran leads; the plan it was run with follows. */}
          {shown !== null && shown.many !== null && (
            <PlannerWithdrawMany
              result={shown.many}
              rule={shown.rule}
              home={shown.home}
              option={option}
              // Only while the inputs are the ones the results ran with.
              findSustainable={
                shown.retired === null ||
                shown.retired.settings !== settings ||
                shown.retired.form !== form ||
                running
                  ? undefined
                  : () => {
                      (shown.retired?.kind === 'studying' ? study : simulate)(true);
                    }
              }
            />
          )}
          {shown?.many != null && shown.crisis !== null && (
            <PlannerCrisisEffect crisis={shown.crisis.name} rows={shown.crisis.rows} />
          )}
          {shown?.beside != null && <PlannerWithdrawBeside plans={shown.beside} />}
          {shown !== null &&
            (typeof shown.result === 'string' ? (
              <p className={styles.warning}>
                The plan from the start entered cannot run on its own: {shown.result}.
              </p>
            ) : (
              <PlannerWithdrawResults
                result={shown.result}
                rule={shown.rule}
                home={shown.home}
                option={option}
              />
            ))}
        </PlannerRan>
      </div>
    </div>
  );
}
