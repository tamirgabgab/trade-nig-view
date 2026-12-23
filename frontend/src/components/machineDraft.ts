import type { Interval } from '../api/bars.ts';
import type { Schemas } from '../api/client.ts';
import { writtenOut } from '../api/expressions.ts';

/**
 * The draft of a watcher's state machine (LK14, ADR 0240). Its rows go to a state by its `id`, so
 * a state can be renamed, and one that is removed leaves the rows that went to it without a target.
 */
export type StateMachine = Schemas['StateMachine'];

/** The state that is always there, first. */
export const IDLE = 0;
const IDLE_NAME = 'Idle';
/** What every state but Idle remembers by itself (the backend's `AUTOMATIC`). */
const AUTOMATIC = ['entry_close', 'entry_high', 'entry_low', 'high_since', 'low_since'];
/** The backend's limits. */
export const MOST = { states: 8, moves: 6, remembered: 4, bars: 250 } as const;

/** A state's `id`; null: the state it was is removed. */
export type Target = number | null;
export interface MoveDraft {
  when: string;
  to: Target;
}
export interface RememberDraft {
  name: string;
  expr: string;
}
export interface StateDraft {
  id: number;
  name: string;
  moves: MoveDraft[];
  limit: number;
  after: Target;
  ring: boolean;
  remember: RememberDraft[];
}
export interface MachineDraft {
  start: MoveDraft[];
  states: StateDraft[];
  cancel: string;
}

/** A state's name, or its number while it has none ('?': it is removed). */
export function nameOf(draft: MachineDraft, id: Target): string {
  if (id === IDLE) return IDLE_NAME;
  const name = draft.states.find((s) => s.id === id)?.name;
  return name === undefined ? '?' : name.trim() || `State ${String(id)}`;
}

/** Whether a row of the state `from` (`limit`: its time limit) may go to `to`: Idle is not left for
 *  Idle, and a time limit leaves its state. */
export const mayGo = (from: number, to: number, limit: boolean): boolean =>
  from !== to || (!limit && from !== IDLE);

/** `draft` with a row of the state `id` that leads to `to`: one it has, by its place, its time
 *  limit, or a new one. */
export function withTarget(
  draft: MachineDraft,
  id: number,
  line: number | 'limit' | 'add',
  to: Target,
): MachineDraft {
  const rows = (moves: MoveDraft[]) =>
    line === 'add'
      ? [...moves, { when: '', to }]
      : moves.map((m, i) => (i === line ? { ...m, to } : m));
  return {
    ...draft,
    start: id === IDLE ? rows(draft.start) : draft.start,
    states: draft.states.map((s) =>
      s.id !== id ? s : line === 'limit' ? { ...s, after: to } : { ...s, moves: rows(s.moves) },
    ),
  };
}

/** `draft` with one more state, which nothing goes to yet. */
export function withState(draft: MachineDraft): MachineDraft {
  const id = Math.max(IDLE, ...draft.states.map((s) => s.id)) + 1;
  const state = {
    id,
    name: `State ${String(id)}`,
    moves: [],
    limit: 20,
    after: IDLE,
    ring: false,
    remember: [],
  };
  return { ...draft, states: [...draft.states, state] };
}

/** A start to one state that rings. */
export function newMachine(): MachineDraft {
  const { states } = withState({ start: [], states: [], cancel: '' });
  return {
    start: [{ when: '', to: 1 }],
    states: states.map((s) => ({ ...s, ring: true })),
    cancel: '',
  };
}

export function withoutState(draft: MachineDraft, id: number): MachineDraft {
  const to = (target: Target) => (target === id ? null : target);
  const moves = (rows: MoveDraft[]) => rows.map((m) => ({ ...m, to: to(m.to) }));
  return {
    ...draft,
    start: moves(draft.start),
    states: draft.states
      .filter((s) => s.id !== id)
      .map((s) => ({ ...s, moves: moves(s.moves), after: to(s.after) })),
  };
}

export function fromMachine(machine: StateMachine): MachineDraft {
  const names = [IDLE_NAME, ...machine.states.map((s) => s.name)];
  const moves = (rows: StateMachine['start'] = []) =>
    rows.map((m) => ({ when: m.when, to: names.indexOf(m.to) }));
  return {
    start: moves(machine.start),
    states: machine.states.map((s, i) => ({
      ...s,
      id: i + 1,
      moves: moves(s.moves),
      after: names.indexOf(s.after),
      remember: s.remember ?? [],
    })),
    cancel: machine.cancel ?? '',
  };
}

/** Each name a state's conditions may read as `@name`, once. */
export const namesOf = (draft: MachineDraft): string[] => [
  ...new Set([
    ...AUTOMATIC,
    ...draft.states.flatMap((s) => s.remember.map((r) => r.name)).filter((n) => n !== ''),
  ]),
];

/**
 * The machine as the backend takes it, its `$name`s written out. An error says which field is
 * empty or lost its state; what the expressions say is the backend's to check.
 */
export async function toMachine(draft: MachineDraft, interval: Interval): Promise<StateMachine> {
  const names = new Map([[IDLE, IDLE_NAME], ...draft.states.map((s) => [s.id, s.name] as const)]);
  const remembered = namesOf(draft);
  const text = (typed: string, what: string) => {
    if (typed.trim() === '') throw new Error(`${what} is empty`);
    return writtenOut(typed, interval, false, remembered);
  };
  const target = (to: Target, what: string) => {
    const name = to === null ? undefined : names.get(to);
    if (name === undefined)
      throw new Error(`${what} went to a state that is removed: pick another`);
    return name;
  };
  const moves = (rows: MoveDraft[], state: string) =>
    Promise.all(
      rows.map(async (m, i) => {
        const what = `${state}, row ${String(i + 1)}`;
        return { when: await text(m.when, what), to: target(m.to, what) };
      }),
    );
  return {
    start: await moves(draft.start, IDLE_NAME),
    states: await Promise.all(
      draft.states.map(async (s) => {
        if (s.name.trim() === '') throw new Error(`${nameOf(draft, s.id)} has no name`);
        return {
          name: s.name,
          limit: s.limit,
          ring: s.ring,
          moves: await moves(s.moves, s.name),
          after: target(s.after, `${s.name}, its time limit,`),
          remember: await Promise.all(
            s.remember.map(async (r, k) => ({
              name: r.name,
              expr: await text(r.expr, `${s.name}, remembered value ${String(k + 1)}`),
            })),
          ),
        };
      }),
    ),
    cancel: draft.cancel.trim() === '' ? null : await text(draft.cancel, 'Cancel'),
  };
}
