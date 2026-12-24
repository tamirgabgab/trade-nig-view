import { create } from 'zustand';

import type { Lane } from '../api/lanes.ts';
import type { AppSettings } from '../api/settings.ts';
import { useLaneStore } from './laneStore.ts';
import { usePlaneStore } from './planeStore.ts';
import { useSchematicStore } from './schematicStore.ts';

/**
 * The names, colours and buses the user gave a rule's lanes in the Logic analyzer (LK9b), by rule
 * (`watcher:<alert id>`, `expression:<its text>`) and lane (its place in the rule's tree; minus its
 * number for a bus). Only the analyzer shows them: the watcher and its log keep their own words.
 * Their home is the settings document (`tools.lanes`); there is no local copy.
 */
export type LaneLooks = AppSettings['tools']['lanes'] & object;
export type LaneLook = Required<LaneLooks[string]>;
export type BusFormat = LaneLook['buses'][string]['format'];

export const NO_LOOK: LaneLook = { names: {}, colors: {}, buses: {} };
/** What the server keeps: the rules (the newest), a name's letters, a bus's lanes and a rule's
 *  buses (`app.models.settings`). */
const MAX_RULES = 100;
export const MAX_NAME = 40;
export const MAX_BITS = 16;
export const MAX_BUSES = 12;

export const nameOf = (look: LaneLook, lane: Pick<Lane, 'id' | 'label'>): string =>
  look.names[lane.id] ?? lane.label;

/** A lane's colour: its own, else the nearest one of the lanes over it (null: the theme's). */
export const colorOf = (look: LaneLook, lane: Pick<Lane, 'id' | 'under'>): string | null =>
  [lane.id, ...lane.under.toReversed()].map((id) => look.colors[id]).find((c) => c !== undefined) ??
  null;

const put = (of: Record<string, string>, id: number, value: string | null) =>
  Object.fromEntries([
    ...Object.entries(of).filter(([k]) => k !== String(id)),
    ...(value === null ? [] : [[String(id), value] as const]),
  ]);

/** `look` with a lane's (or a bus's) name or colour changed; null: its own again. */
export const restyled = (
  look: LaneLook,
  id: number,
  change: { name?: string | null; color?: string | null },
): LaneLook => ({
  ...look,
  names: change.name === undefined ? look.names : put(look.names, id, change.name),
  colors: change.color === undefined ? look.colors : put(look.colors, id, change.color),
});

/** `look` with `lanes` in the bus `id` (in a new one when `id` is a lane's) and in no other. A bus
 *  left with fewer than two lanes is none, and its name and colour go with it. */
export function combined(look: LaneLook, id: number, lanes: readonly number[]): LaneLook {
  const bus = id < 0 ? -id : Math.max(0, ...Object.keys(look.buses).map(Number)) + 1;
  const format = look.buses[bus]?.format ?? 'bits';
  const all: LaneLook['buses'] = { ...look.buses, [bus]: { lanes: [], format } };
  const buses = Object.fromEntries(
    Object.entries(all)
      .map(([n, b]) => {
        const kept = Number(n) === bus ? [...lanes] : b.lanes.filter((at) => !lanes.includes(at));
        return [n, { lanes: kept, format: b.format }] as const;
      })
      .filter(([, b]) => b.lanes.length > 1),
  );
  const kept = (of: Record<string, string>) =>
    Object.fromEntries(
      Object.entries(of).filter(([k]) => !k.startsWith('-') || k.slice(1) in buses),
    );
  return { names: kept(look.names), colors: kept(look.colors), buses };
}

const isEmpty = ({ names, colors, buses }: LaneLook) =>
  [names, colors, buses].every((of) => Object.keys(of).length === 0);

/** As many rules as the server keeps, the last ones changed. */
export const newest = (looks: LaneLooks): LaneLooks =>
  Object.fromEntries(Object.entries(looks).slice(-MAX_RULES));

export const useLaneLooks = create<{
  looks: LaneLooks;
  setLook: (rule: string, look: LaneLook) => void;
}>()((set) => ({
  looks: {},
  setLook: (rule, look) => {
    set((s) => {
      const others = Object.entries(s.looks).filter(([r]) => r !== rule);
      const own: typeof others = isEmpty(look) ? [] : [[rule, look]];
      return { looks: newest(Object.fromEntries([...others, ...own])) };
    });
  },
}));

/** The look of `rule` as saved, whole. */
export const lookOf = (looks: LaneLooks, rule: string): LaneLook => {
  const look = looks[rule];
  return look === undefined ? NO_LOOK : { ...NO_LOOK, ...look };
};

const shapeOf = (text: string) => text.replaceAll(/\d+(\.\d+)?/g, '#');
/** The texts a look was carried to in this visit, each with the one it was given on. */
const carried = new Map<string, string>();

/** The expression of the indicator `uid` is changed. One rewritten in its numbers only (a threshold,
 *  a length) has the same lanes: its look goes with it, and stays too on the text it was given on
 *  (another chart's, a template's). From there on it moves, so tuning a number leaves no copy at
 *  each value, and back on the first text the newest look counts. One written otherwise starts
 *  plain, and unfolded as a new one is. */
export function carryLook(uid: string, from: string, to: string): void {
  if (from === to) return;
  if (shapeOf(from) !== shapeOf(to)) {
    const { target, open } = useLaneStore.getState();
    if (target?.kind === 'expression' && target.uid === uid) open(target);
    return;
  }
  const { looks, setLook } = useLaneLooks.getState();
  const look = lookOf(looks, `expression:${from}`);
  const first = carried.get(from);
  if (first !== undefined) {
    carried.delete(from);
    setLook(`expression:${from}`, NO_LOOK);
  } else if (isEmpty(look)) return;
  if (to === first) setLook(`expression:${to}`, look);
  else if (looks[`expression:${to}`] === undefined) {
    setLook(`expression:${to}`, look);
    carried.set(to, first ?? from);
  } // else: another expression's, with a look of its own
}

/** A deleted watcher that was put back is `to` now: the look of its lanes goes with it, and so do
 *  the panels that show it. */
export function followWatcher(from: string, to: string): void {
  const { looks, setLook } = useLaneLooks.getState();
  setLook(`watcher:${to}`, lookOf(looks, `watcher:${from}`));
  setLook(`watcher:${from}`, NO_LOOK);
  const shown = (target: { kind: string; alertId?: string } | null) =>
    target?.kind === 'watcher' && target.alertId === from;
  const target = { kind: 'watcher', alertId: to } as const;
  if (shown(useLaneStore.getState().target)) useLaneStore.setState({ target });
  if (shown(usePlaneStore.getState().target)) usePlaneStore.setState({ target });
  if (shown(useSchematicStore.getState().target)) useSchematicStore.setState({ target });
}
