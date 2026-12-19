import { WHOLE, type PlannerSettings } from './plannerSettings.ts';

/**
 * The Planner's forms follow Settings › Planner (DEF8, ADR 0138): each field below holds
 * Settings' value until the user types one of its own. The forms stay whole values (a saved plan
 * or scenario is what was on screen); `Follows` lists, for each form, the fields still following,
 * and Settings writes only those. A field leaves the list when an edit changes it; Reset inputs
 * and the "Save as my default" / "Reset to app default" buttons put it back; a loaded plan
 * follows nothing (it opens with its own values).
 */

/** A form's field (its path, "taxes.gains") and the Settings › Planner field it follows. */
export type Fields = Readonly<Record<string, string>>;

/** The Market tab's form (both options' own). A fund's gains tax is the capital gains'. */
export const FORM_FIELDS: Fields = {
  'taxes.gains': 'gains_tax_pct',
  'taxes.dividend': 'dividend_tax_pct',
  'inflation.mode': 'inflation_mode',
  'inflation.mean': 'inflation_mean_pct',
  'inflation.sd': 'inflation_sd_pct',
  'inflation.persistence': 'inflation_persistence',
  'vehicles.study.ceiling': 'study_fund.ceiling',
  'vehicles.study.management': 'study_fund.management_pct',
  'vehicles.study.deposit': 'study_fund.deposit_pct',
  'vehicles.study.gains': 'gains_tax_pct',
  'vehicles.provident.ceiling': 'provident_fund.ceiling',
  'vehicles.provident.management': 'provident_fund.management_pct',
  'vehicles.provident.deposit': 'provident_fund.deposit_pct',
  'vehicles.provident.gains': 'gains_tax_pct',
};
/** Withdraw's Simulate and a retirement's two phases. */
export const WITHDRAW_FIELDS: Fields = {
  'many.runs': 'worlds',
  'many.seed': 'seed',
  'many.block': 'block_months',
  'retire.runs': 'retire_worlds',
  'retire.provident': 'provident',
  'retire.retirementAge': 'retirement_age',
  'retire.early': 'early_study_tax_pct',
};
/** Compare's Simulate, and the Planner's objective (TY0), which Compare's settings hold. */
export const COMPARE_FIELDS: Fields = {
  'simulation.runs': 'worlds',
  'simulation.seed': 'seed',
  'simulation.blockMonths': 'block_months',
  ...Object.fromEntries(
    ['kind', 'discount_pct', 'bequest', 'gamma', 'penalty', 'years'].map((k) => [
      `objective.${k}`,
      `objective.${k}`,
    ]),
  ),
};

/** Each form's fields that still follow Settings. */
export interface Follows {
  form: string[];
  other: string[];
  compare: string[];
  withdraw: string[];
  withdrawOther: string[];
}
export type FollowTarget = keyof Follows;
export const TABLES: Record<FollowTarget, Fields> = {
  form: FORM_FIELDS,
  other: FORM_FIELDS,
  compare: COMPARE_FIELDS,
  withdraw: WITHDRAW_FIELDS,
  withdrawOther: WITHDRAW_FIELDS,
};
export const TARGETS = Object.keys(TABLES) as FollowTarget[];

/** What each default button saves and resets: a group of a form's fields. */
export const GROUPS = {
  compare: ['simulation.runs', 'simulation.seed', 'simulation.blockMonths'],
  withdraw: ['many.runs', 'many.seed', 'many.block'],
  retire: ['retire.runs', 'retire.provident', 'retire.retirementAge', 'retire.early'],
  // A fund's gains tax is saved from the account's (one Settings field).
  market: Object.keys(FORM_FIELDS).filter((p) => !p.endsWith('.gains') || p === 'taxes.gains'),
} as const satisfies Record<string, readonly string[]>;

type Tree = Record<string, unknown>;

export function getPath(tree: unknown, path: string): unknown {
  let node = tree;
  for (const key of path.split('.')) {
    if (typeof node !== 'object' || node === null) return undefined;
    node = (node as Tree)[key];
  }
  return node;
}

/** `tree` with `path` set to `value`, a copy along the path only (the same object when equal). */
export function setPath<T>(tree: T, path: string, value: unknown): T {
  const [key = '', ...rest] = path.split('.');
  const node = tree as Tree;
  const next = rest.length === 0 ? value : setPath(node[key], rest.join('.'), value);
  return Object.is(node[key], next) ? tree : ({ ...node, [key]: next } as T);
}

/** `form` with every field of `paths` at Settings' value. */
export function withSettings<T>(
  form: T,
  paths: readonly string[],
  fields: Fields,
  p: PlannerSettings,
): T {
  return paths.reduce((out, path) => {
    const key = fields[path];
    return key === undefined ? out : setPath(out, path, getPath(p, key));
  }, form);
}

/** The fields of `paths` an edit left as they were (the ones it changed stop following). */
export const stillFollowing = (before: unknown, after: unknown, paths: readonly string[]) =>
  paths.filter((path) => Object.is(getPath(before, path), getPath(after, path)));

/** The fields of a form at their app default before DEF8 follow Settings (a form stored before
 *  DEF8, or a fresh one); one typed away from it keeps its value. */
export const atDefault = (form: unknown, fields: Fields, defaults: PlannerSettings) =>
  Object.keys(fields).filter((path) => {
    const key = fields[path];
    return key !== undefined && Object.is(getPath(form, path), getPath(defaults, key));
  });

/** Stored lists, each only of its form's fields; anything else is `fallback`. A field the stored
 *  form (`raw`) does not have yet, added by a later round, follows when it is in `fallback`. */
export function readFollowing(
  stored: unknown,
  fields: Fields,
  fallback: string[],
  raw?: unknown,
): string[] {
  if (!(Array.isArray(stored) && stored.every((p) => typeof p === 'string' && p in fields))) {
    return fallback;
  }
  const list = stored as string[];
  const added = fallback.filter((p) => !list.includes(p) && getPath(raw, p) === undefined);
  return added.length ? [...list, ...added] : list;
}

/** Settings › Planner with a group of a form's fields saved into it (whole numbers rounded). */
export function savedFrom(
  planner: PlannerSettings,
  form: unknown,
  group: readonly string[],
  fields: Fields,
): PlannerSettings {
  return group.reduce((out, path) => {
    const key = fields[path];
    if (key === undefined) return out;
    const v = getPath(form, path);
    return setPath(out, key, typeof v === 'number' && WHOLE.includes(key) ? Math.round(v) : v);
  }, planner);
}

/** Settings › Planner with a group's fields back at the app's defaults. */
export function resetFrom(
  planner: PlannerSettings,
  defaults: PlannerSettings,
  group: readonly string[],
  fields: Fields,
): PlannerSettings {
  return group.reduce((out, path) => {
    const key = fields[path];
    return key === undefined ? out : setPath(out, key, getPath(defaults, key));
  }, planner);
}
