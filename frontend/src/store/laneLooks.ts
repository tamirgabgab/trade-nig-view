import { create } from 'zustand';

import type { Lane } from '../api/lanes.ts';
import type { AppSettings } from '../api/settings.ts';

/**
 * The names, colours and buses the user gave a rule's lanes in the Logic analyzer (LK9b), by rule
 * (`watcher:<alert id>`, `expression:<uid>`) and lane (its condition's text). Only the analyzer
 * shows them: the watcher and its log keep their own words. Their home is the settings document
 * (`tools.lanes`); there is no local copy.
 */
export type LaneLooks = AppSettings['tools']['lanes'] & object;
export type LaneLook = Required<LaneLooks[string]>;
export type LaneBus = LaneLook['buses'][number];
export type BusFormat = LaneBus['format'];

export const NO_LOOK: LaneLook = { names: {}, colors: {}, buses: [] };
/** What the server keeps: the rules (the newest), a name's letters, a bus's lanes and a rule's
 *  buses (`app.models.settings`). */
const MAX_RULES = 100;
export const MAX_NAME = 40;
export const MAX_BITS = 16;
export const MAX_BUSES = 12;

/** The bus a lane's key names (`bus:2`), -1 for a condition's. */
export const busAt = (key: string): number => Number(/^bus:(\d+)$/.exec(key)?.[1] ?? -1);

export const nameOf = (look: LaneLook, lane: Pick<Lane, 'key' | 'label'>): string =>
  look.buses[busAt(lane.key)]?.name ?? look.names[lane.key] ?? lane.label;

/** The colour given to a lane or a bus itself. */
export const ownColor = (look: LaneLook, key: string): string | null =>
  look.buses[busAt(key)]?.color ?? look.colors[key] ?? null;

/** A lane's colour: its own, else the nearest one of the lanes over it (null: the theme's). */
export const colorOf = (look: LaneLook, lane: Pick<Lane, 'key' | 'under'>): string | null =>
  [lane.key, ...lane.under.toReversed()]
    .map((key) => ownColor(look, key))
    .find((c) => c !== null) ?? null;

const put = (of: Record<string, string>, key: string, value: string | null) =>
  Object.fromEntries([
    ...Object.entries(of).filter(([k]) => k !== key),
    ...(value === null ? [] : [[key, value] as const]),
  ]);

/** `look` with a lane's (or a bus's) name, colour or format changed; null: its own again. */
export function restyled(
  look: LaneLook,
  key: string,
  change: { name?: string | null; color?: string | null; format?: BusFormat },
): LaneLook {
  const at = busAt(key);
  if (at >= 0)
    return { ...look, buses: look.buses.map((b, n) => (n === at ? { ...b, ...change } : b)) };
  return {
    ...look,
    names: change.name === undefined ? look.names : put(look.names, key, change.name),
    colors: change.color === undefined ? look.colors : put(look.colors, key, change.color),
  };
}

/** `look` with the lanes `keys` in the bus `key` (in a new one when `key` is a lane's) and in no
 *  other. A bus left with fewer than two lanes is none. */
export function combined(look: LaneLook, key: string, keys: readonly string[]): LaneLook {
  const at = busAt(key);
  const buses = look.buses.map((bus, n) => ({
    ...bus,
    lanes: n === at ? [...keys] : bus.lanes.filter((k) => !keys.includes(k)),
  }));
  if (at < 0) buses.push({ lanes: [...keys], format: 'bits', name: null, color: null });
  return { ...look, buses: buses.filter((bus) => bus.lanes.length > 1) };
}

const isEmpty = ({ names, colors, buses }: LaneLook) =>
  buses.length + Object.keys(names).length + Object.keys(colors).length === 0;

export const useLaneLooks = create<{
  looks: LaneLooks;
  setLook: (rule: string, look: LaneLook) => void;
}>()((set) => ({
  looks: {},
  setLook: (rule, look) => {
    set((s) => {
      const others = Object.entries(s.looks).filter(([r]) => r !== rule);
      const own: typeof others = isEmpty(look) ? [] : [[rule, look]];
      return { looks: Object.fromEntries([...others, ...own].slice(-MAX_RULES)) };
    });
  },
}));

/** The look of `rule` as saved, whole. */
export const lookOf = (looks: LaneLooks, rule: string): LaneLook => {
  const look = looks[rule];
  return look === undefined ? NO_LOOK : { ...NO_LOOK, ...look };
};
