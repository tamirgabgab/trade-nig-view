import { DEFAULT_HOME, toHomeRequest } from '../store/plannerHomeStore.ts';
import {
  DEFAULT_FORM,
  DEFAULT_RATE_SCENARIO,
  DEFAULT_WITHDRAW,
  inflationRequest,
  readForm,
  toRequest,
  type PlannerForm,
} from '../store/plannerStore.ts';
import { toScenario } from './compare.ts';
import { DEFAULT_OBJECTIVE } from './objective.ts';
import { toWithdraw, toWithdrawSimulate, toWithdrawStudy } from './withdraw.ts';

const TAXES = {
  purchase: [{ up_to: null, rate_pct: 8 }],
  betterment: { rate_pct: 25, single_home: false, ceiling: 5_008_000, linear: true, brackets: [] },
};
const STEPS = {
  ...DEFAULT_RATE_SCENARIO,
  on: true,
  steps: [
    { month: 0, rate: 4.5, inflation: 3 },
    { month: 60, rate: 2, inflation: 1.5 },
    { month: 24, rate: 6.5, inflation: 5.2 },
  ],
};
const SENT = {
  steps: [
    { month: 0, rate_pct: 4.5, inflation_pct: 3 },
    { month: 24, rate_pct: 6.5, inflation_pct: 5.2 },
    { month: 60, rate_pct: 2, inflation_pct: 1.5 },
  ],
};
const withScenario = (scenario = STEPS): PlannerForm => ({
  ...DEFAULT_FORM,
  inflation: { ...DEFAULT_FORM.inflation, mode: 'historical', scenario },
});

describe('the rate and inflation scenario in the requests', () => {
  it('is sent by every request builder of the planner, beside the index chosen without it', () => {
    const form = withScenario();
    const expected = { mode: 'historical', mean_pct: 2.5, scenario: SENT };
    const requests = [
      toRequest(form),
      toHomeRequest(DEFAULT_HOME, form.inflation, TAXES),
      toScenario({
        market: { a: form, b: form, c: form, d: form },
        home: { a: DEFAULT_HOME, b: DEFAULT_HOME, c: DEFAULT_HOME, d: DEFAULT_HOME },
        taxes: { a: TAXES, b: TAXES, c: TAXES, d: TAXES },
        contents: {
          a: { home: true, deposits: false },
          b: { home: false, deposits: false },
          c: { home: false, deposits: false },
          d: { home: false, deposits: false },
        },
        count: 2,
        pair: ['a', 'b'],
        discount: 0,
        objective: DEFAULT_OBJECTIVE,
      }),
      toWithdraw(DEFAULT_WITHDRAW, form),
      toWithdrawStudy(DEFAULT_WITHDRAW, form),
      toWithdrawSimulate(DEFAULT_WITHDRAW, form),
    ];
    for (const request of requests) expect(request.inflation).toMatchObject(expected);
    // The Market tab's plan handed to Withdraw has it too.
    const plan = toWithdraw({ ...DEFAULT_WITHDRAW, source: 'plan' }, form).plan;
    expect(plan?.inflation).toMatchObject(expected);
  });

  it('is left out when off, and a period is sent as its first day', () => {
    expect(inflationRequest(DEFAULT_FORM.inflation)).not.toHaveProperty('scenario');
    const period = withScenario({ ...STEPS, kind: 'period', period: '2008-01' });
    expect(inflationRequest(period.inflation).scenario).toEqual({ period: '2008-01-01' });
  });
});

describe('a stored form', () => {
  it('loads with the scenario off when it was saved before there was one', () => {
    const older: Record<string, unknown> = { ...DEFAULT_FORM.inflation, mean: 3 };
    delete older['scenario'];
    const read = readForm({ ...DEFAULT_FORM, inflation: older });
    expect(read?.inflation).toEqual({ ...DEFAULT_FORM.inflation, mean: 3 });
  });

  it('keeps a saved scenario and replaces only a damaged part', () => {
    expect(readForm(withScenario())?.inflation.scenario).toEqual(STEPS);
    const damaged = { ...STEPS, kind: 'other', steps: 'none', period: '2008' };
    const read = readForm({
      ...DEFAULT_FORM,
      inflation: { ...DEFAULT_FORM.inflation, scenario: damaged },
    });
    expect(read?.inflation.scenario).toEqual({ ...DEFAULT_RATE_SCENARIO, on: true });
    // A first step off month 0 (or a later one on it) would be refused by every run.
    const moved = {
      ...STEPS,
      steps: [
        { ...STEPS.steps[0], month: 5 },
        { ...STEPS.steps[1], month: 0 },
      ],
    };
    const fixed = readForm(withScenario(moved as typeof STEPS))?.inflation.scenario.steps;
    expect(fixed?.map((step) => step.month)).toEqual([0, 1]);
  });
});
