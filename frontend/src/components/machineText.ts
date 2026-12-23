import type { MachineRead, StateCover } from '../api/machine.ts';
import { format, plural } from './formatNumber.ts';
import { IDLE, type MachineDraft, nameOf } from './machineDraft.ts';
import { CANCEL, type Part, partOf } from './machineLayout.ts';

/** What moved a machine to a state, when it was not a row (the backend's numbers, LK14). */
const [BY_CANCEL, BY_LIMIT, NOT_KNOWN] = [-1, -2, -3];

const count = (n: number) => format(n, 'count');
const leftBy = (c: StateCover) => c.moves.reduce((a, b) => a + b, c.cancelled + c.timed_out);

/** Where a machine stands after a bar's close. */
export interface Standing {
  /** Its state's number (null: not known). */
  state: number | null;
  /** For how long: "4 bars, 16 left" ('': that is not known). */
  held: string;
  /** What this very bar did. */
  step: string;
  /** The part that moved it on this bar. */
  moved: Part | null;
  /** What it remembers, as shown. */
  values: ReadonlyMap<string, string>;
}

/** Where the machine of `draft`, numbered as the answer numbers it, stands on the bar at `at`. */
export function standingAt(
  read: MachineRead,
  draft: MachineDraft,
  at: number,
  decimals: number,
): Standing {
  const now = read.states.charAt(at);
  if (now === '-')
    return {
      state: null,
      held: '',
      step: 'The bars before it could have left it in more than one state.',
      moved: null,
      values: new Map(),
    };
  const state = Number(now);
  const k = read.steps.findLastIndex((s) => s.at <= at);
  const step = read.steps[k];
  const [bars, limit] = [step === undefined ? null : at - step.at, draft.states[state - 1]?.limit];
  const said = bars === null ? '' : bars === 0 ? 'entered now' : plural(bars, 'bar');
  const from = read.steps[k - 1]?.state ?? IDLE; // a run starts in Idle
  const by =
    step === undefined || bars !== 0 || step.cause === NOT_KNOWN
      ? null
      : step.cause === BY_CANCEL
        ? { part: CANCEL, text: 'Cancel' }
        : step.cause === BY_LIMIT
          ? { part: partOf(from, 'limit'), text: 'its time limit' }
          : { part: partOf(from, step.cause), text: `row ${count(step.cause + 1)}` };
  return {
    state,
    held: bars === null || limit === undefined ? said : `${said}, ${count(limit - bars)} left`,
    step:
      by !== null
        ? `Entered on this bar from ${nameOf(draft, from)}, by ${by.text}.`
        : bars === 0
          ? 'Known from this bar on: every way it could have gone met here.'
          : 'No step on this bar.',
    moved: by?.part ?? null,
    values: new Map(
      step?.remembered.map(({ name, value, price }) => [
        name,
        price ? format(value, 'price', { decimals }) : format(value, 'number'),
      ]),
    ),
  };
}

/** The part an error is about, by the state it names ("Breakout, row 2 is empty"), or null. */
export function partSaid(draft: MachineDraft, error: string): Part | null {
  const said = error.split(/[,:]/).map((words) => words.trim());
  const owners = [IDLE, ...draft.states.map((s) => s.id)].map((id) => [id, nameOf(draft, id)]);
  for (const [i, words] of said.entries()) {
    if (words === 'Cancel') return partOf(CANCEL, 'when');
    const owner = owners.find(
      ([, name]) => words === name || words === `${String(name)} has no name`,
    );
    if (owner === undefined) continue;
    const row = /^row (\d+)/.exec(said[i + 1] ?? '')?.[1];
    return row === undefined ? String(owner[0]) : partOf(String(owner[0]), Number(row) - 1);
  }
  return null;
}

/** Whether `cover` counts a machine of `draft`'s shape: the same states with as many rows. */
export const fits = (draft: MachineDraft, cover: readonly StateCover[]): boolean =>
  [draft.start, ...draft.states.map((s) => s.moves)].map((rows) => rows.length).join() ===
  cover.map((c) => c.moves.length).join();

/** A line of the drawing: what stands before it (a row's number, or what picture), its text, and
 *  at its right end how often it happened, or a value. */
export interface LineText {
  lead: string;
  text: string;
  right: string;
  never: boolean;
}

/** The parts of `part`: the state's draft (none: Idle's or the cancel's), its counts and its line. */
function partsOf(draft: MachineDraft, part: Part, cover: readonly StateCover[] | null) {
  const [owner = '', line] = part.split(' ');
  const at = draft.states.findIndex((s) => String(s.id) === owner);
  const state = draft.states[at];
  return { owner, line, state, covered: cover?.[at + 1], rows: state?.moves ?? draft.start };
}

const cancelled = (cover: readonly StateCover[]) => cover.reduce((n, c) => n + c.cancelled, 0);

export function lineOf(
  draft: MachineDraft,
  part: Part,
  cover: readonly StateCover[] | null,
  values: ReadonlyMap<string, string> | undefined,
): LineText {
  const { owner, line, state, covered, rows } = partsOf(draft, part, cover);
  const shown = (lead: string, text: string, n?: number) => ({
    lead,
    text,
    right: n === undefined ? '' : count(n),
    never: n === 0,
  });
  if (owner === CANCEL)
    return line === undefined
      ? shown('', 'Cancel, any state → Idle', cover === null ? undefined : cancelled(cover))
      : shown('', draft.cancel.trim() || 'No condition');
  if (line === undefined) return shown('', nameOf(draft, Number(owner)));
  if (line === 'add') return shown('add', 'Add a row');
  if (line === 'limit')
    return shown('limit', `after ${plural(state?.limit ?? 0, 'bar')}`, covered?.timed_out);
  if (line.startsWith('@')) {
    const kept = state?.remember[Number(line.slice(1))];
    const right = values?.get(kept?.name ?? '') ?? '';
    return { ...shown('', `@${kept?.name ?? ''} = ${kept?.expr ?? ''}`), right };
  }
  const k = Number(line);
  return shown(count(k + 1), rows[k]?.when.trim() || 'No condition', covered?.moves[k]);
}

/** A part in whole words, for its tooltip and under the drawing: its text, where it leads, and how
 *  often it did. */
export function aboutPart(
  draft: MachineDraft,
  part: Part,
  cover: readonly StateCover[] | null,
): string {
  const { owner, line, state, covered, rows } = partsOf(draft, part, cover);
  const name = owner === CANCEL ? '' : nameOf(draft, Number(owner));
  const end = (n: number | undefined) => {
    if (n === undefined || covered === undefined) return '.';
    const all = leftBy(covered);
    const share = all === 0 ? '' : ` (${format(n / all, 'fraction')})`;
    return `: ${count(n)} of the ${plural(all, 'time')} it left ${name}${share}.`;
  };
  if (owner === CANCEL) {
    const by = cover?.flatMap((c) =>
      c.cancelled > 0 ? [`${count(c.cancelled)} from ${c.name}`] : [],
    );
    const times = cover === null ? '' : `: ${plural(cancelled(cover), 'time')}`;
    const which = by === undefined || by.length === 0 ? '' : ` (${by.join(', ')})`;
    return draft.cancel.trim() === ''
      ? 'Nothing cancels it.'
      : `From any state back to Idle when ${draft.cancel.trim()}${times}${which}.`;
  }
  if (line === undefined) {
    const rings = state?.ring === true ? ' Entering it rings.' : '';
    if (covered === undefined) return `${name}.${rings}`;
    const stay =
      covered.stay === null
        ? ''
        : `, for ${format(covered.stay, 'number')} bars at the median and ${count(covered.longest ?? 0)} at the most`;
    return `${name}: ${state === undefined ? 'gone back to' : 'entered'} ${plural(covered.entries, 'time')}${stay}.${rings}`;
  }
  if (line === 'add') return `Add a row to ${name}.`;
  if (line === 'limit')
    return `After ${plural(state?.limit ?? 0, 'bar')} in ${name}, to ${nameOf(draft, state?.after ?? null)}${end(covered?.timed_out)}`;
  if (line.startsWith('@')) {
    const kept = state?.remember[Number(line.slice(1))];
    return `@${kept?.name ?? ''} = ${kept?.expr ?? ''}, taken on the bar that enters ${name}.`;
  }
  const row = rows[Number(line)];
  return `When ${row?.when.trim() || 'its condition holds'}, to ${nameOf(draft, row?.to ?? null)}${end(covered?.moves[Number(line)])}`;
}
