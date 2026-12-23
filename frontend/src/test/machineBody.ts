/** `/api/machine` for the tests: a run of the breakout template on any bars. */
import type { Followed, MachineRead, StateCover } from '../api/machine.ts';
import type { StateMachine } from '../components/machineDraft.ts';
import templates from '../components/machineTemplates.json';

export const MACHINE = (templates[0] as (typeof templates)[number]).machine as StateMachine;

const cover = (name: string, more: Partial<StateCover>): StateCover => ({
  name,
  bars: 0,
  entries: 0,
  moves: [],
  cancelled: 0,
  timed_out: 0,
  stay: null,
  longest: null,
  here: 0,
  ...more,
});

export const COVERAGE: MachineRead['coverage'] = {
  first: '2001-12-24',
  last: '2026-12-18',
  bars: 6_240,
  unknown: 40,
  states: [
    cover('Idle', { bars: 4_500, entries: 161, moves: [161], stay: 23, longest: 139 }),
    cover('Breakout', {
      bars: 640,
      entries: 161,
      moves: [145],
      cancelled: 7,
      timed_out: 9,
      stay: 1,
      longest: 20,
    }),
    cover('Pullback', {
      bars: 700,
      entries: 145,
      moves: [74],
      cancelled: 33,
      timed_out: 38,
      stay: 3.5,
      longest: 20,
    }),
    cover('Continuation', { bars: 360, entries: 74, timed_out: 74, stay: 5, longest: 5 }),
  ],
};

/** On `time`: Idle, then on the last three bars a breakout, held, and its pullback. */
export function machineOf(time: (string | number)[]): MachineRead {
  const n = time.length;
  const level = { name: 'level', value: 187.4, price: true };
  return {
    interval: '1D',
    adjusted: true,
    extended: false,
    time,
    states: '112'.padStart(n, '0').slice(-n),
    steps: [
      { at: n - 3, state: 1, cause: 0, remembered: [level] },
      { at: n - 1, state: 2, cause: 0, remembered: [level, { ...level, name: 'top', value: 190 }] },
    ],
    coverage: COVERAGE,
  };
}

/** What followed each state after 5 and 10 bars, the last one in too few cases. */
export function followedOf(more: Partial<Followed> = {}): Followed {
  const horizons = (n: number) =>
    [5, 10].map((horizon) => ({
      horizon,
      n,
      too_few: n < 20,
      mean_net: 0.012 * horizon,
      hit_rate: 0.55,
      baseline_n: 6_000,
      baseline_mean: 0.004 * horizon,
      edge: 0.008 * horizon,
      edge_ci: { low: -0.01, high: 0.02 * horizon },
      dates: n,
      q: 0.04,
      significant: horizon === 10,
      nw_n: n,
    }));
  return {
    coverage: COVERAGE,
    states: [
      { name: 'Breakout', horizons: horizons(150) },
      { name: 'Pullback', horizons: horizons(140) },
      { name: 'Continuation', horizons: horizons(12) },
    ],
    side: 'long',
    minimum: 20,
    costs: 'commission 0.05% a fill',
    set_size: 1,
    studied: 1,
    left_out: [],
    survivorship: 'Today’s symbols.',
    fdr_q: 0.1,
    family: 6,
    tried: 14,
    ...more,
  };
}
