import type { TaxPresets } from '../api/planner.ts';
import {
  homesOf,
  readHome,
  resolveTaxes,
  savedName,
  usePlannerHomeStore,
  type HomeForm,
} from '../store/plannerHomeStore.ts';
import {
  bySlot,
  followed,
  formsOf,
  isRecord,
  linked,
  readCompare,
  readContents,
  readForm,
  readWithdraw,
  usePlannerStore,
  withdrawsOf,
  type CompareSettings,
  type OptionContents,
  type PlannerForm,
  type Slot,
  type WithdrawSettings,
} from '../store/plannerStore.ts';
import { askFirst } from '../components/askFirst.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** 2 (K4): option B's apartment is sold on its own "Sold on"; version 1 sold it on A's. */
const VERSION = 2;

/** Everything a comparison is made of, as it is saved under a name. */
export interface ScenarioState {
  version: typeof VERSION;
  /** Option B is option A (then `b` holds the same as `a`). */
  same: boolean;
  market: Record<Slot, PlannerForm>;
  home: Record<Slot, HomeForm>;
  contents: Record<Slot, OptionContents>;
  compare: CompareSettings;
  /** The Withdraw tab's settings of each option (absent from a scenario saved before them). */
  withdraw?: Record<Slot, WithdrawSettings>;
}

/**
 * The planner as it stands. An apartment that names a saved tax table carries the table itself
 * (as an edit of it): a saved table can change or go later, and a scenario must not with it.
 * A built-in table is named only: its id says which year's it is.
 */
export function captureScenario(presets: TaxPresets | undefined): ScenarioState {
  const market = usePlannerStore.getState();
  const homes = usePlannerHomeStore.getState();
  const withTables = (home: HomeForm): HomeForm => {
    const taxes = resolveTaxes(home, homes.saved, presets);
    if (taxes === null) return home;
    const own = <T>(choice: HomeForm['purchaseTax' | 'betterment'], table: T) =>
      savedName(choice.preset) === null ? choice : { preset: choice.preset, edited: table };
    return {
      ...home,
      purchaseTax: own(home.purchaseTax, taxes.purchase) as HomeForm['purchaseTax'],
      betterment: own(home.betterment, taxes.betterment) as HomeForm['betterment'],
    };
  };
  const { a, b } = linked(market.same, homesOf(homes));
  return {
    version: VERSION,
    same: market.same,
    market: linked(market.same, formsOf(market)),
    home: { a: withTables(a), b: withTables(b) },
    contents: market.contents,
    compare: market.compare,
    withdraw: linked(market.same, withdrawsOf(market)),
  };
}

/** A saved state, checked: it throws with a message for the page when it cannot be used. */
export function parseScenarioState(value: unknown): ScenarioState {
  const state = isRecord(value) ? value : {};
  const version = state['version'];
  if (typeof version === 'number' && version > VERSION) {
    throw new Error('This scenario was saved by a newer version of ChartLab.');
  }
  const pair = <T>(of: unknown, read: (form: unknown) => T | null): Record<Slot, T> | null => {
    const [a, b] = isRecord(of) ? [read(of['a']), read(of['b'])] : [null, null];
    return a === null || b === null ? null : { a, b };
  };
  const market = pair(state['market'], readForm);
  const home = pair(state['home'], readHome);
  // Read field by field; a scenario saved before the tab had settings has none.
  // Both options' entries must be there: anything else is a scenario without these settings.
  const withdraw = pair(state['withdraw'], (v) => (isRecord(v) ? readWithdraw(v) : null));
  if ((version !== VERSION && version !== 1) || market === null || home === null) {
    throw new Error('This is not a planner scenario.');
  }
  const contents = readContents(state['contents']);
  // Saved before K4, two apartments were both sold on A's "Sold on": the result stays as saved.
  const both = version === 1 && contents.a.home && contents.b.home;
  return {
    version: VERSION,
    same: state['same'] !== false,
    market,
    home: both ? { a: home.a, b: { ...home.b, end: home.a.end } } : home,
    contents,
    compare: readCompare(state['compare']),
    ...(withdraw === null ? {} : { withdraw }),
  };
}

/** Put a scenario into the tabs, option A on screen; one saved before the Withdraw tab had
 * settings leaves them as they are. */
export function applyScenario(state: ScenarioState): void {
  usePlannerStore.setState((s) => {
    // A scenario saved before the Withdraw tab had settings: each option keeps its own, and
    // what of it follows Settings › Planner.
    const follows =
      state.withdraw === undefined
        ? bySlot(s.slot, s.follows.withdraw, s.follows.withdrawOther)
        : null;
    return {
      loads: s.loads + 1,
      same: state.same,
      slot: 'a',
      withdraw: (state.withdraw ?? withdrawsOf(s)).a,
      withdrawOther: (state.withdraw ?? withdrawsOf(s)).b,
      form: state.market.a,
      other: state.market.b,
      contents: state.contents,
      compare: state.compare,
      // A saved scenario opens with its own values: none follows Settings › Planner (DEF8).
      follows: {
        form: [],
        other: [],
        compare: [],
        withdraw: follows?.a ?? [],
        withdrawOther: follows?.b ?? [],
      },
    };
  });
  usePlannerHomeStore.setState({ slot: 'a', home: state.home.a, other: state.home.b });
}

/**
 * One option of a saved scenario as option B (UX7): option A stays as it is on screen, now with
 * forms of its own apart from B, and B takes the chosen option's forms and what it holds.
 */
export function applyAsOptionB(state: ScenarioState, from: Slot): void {
  const market = usePlannerStore.getState();
  const forms = linked(market.same, formsOf(market));
  const plans = linked(market.same, withdrawsOf(market));
  const homes = linked(market.same, homesOf(usePlannerHomeStore.getState()));
  usePlannerStore.setState((s) => ({
    loads: s.loads + 1,
    same: false,
    slot: 'a',
    form: forms.a,
    other: state.market[from],
    withdraw: plans.a,
    withdrawOther: state.withdraw?.[from] ?? plans.b,
    contents: { ...s.contents, b: state.contents[from] },
    // Option A keeps what follows Settings; B, from a saved scenario, follows nothing (DEF8).
    follows: {
      ...s.follows,
      form: linked(s.same, bySlot(s.slot, s.follows.form, s.follows.other)).a,
      other: [],
      withdraw: linked(s.same, bySlot(s.slot, s.follows.withdraw, s.follows.withdrawOther)).a,
      withdrawOther: [],
    },
  }));
  usePlannerHomeStore.setState({ slot: 'a', home: homes.a, other: state.home[from] });
}

/**
 * The tabs' inputs as they are, and how to put them back (UX7: Undo after Reset inputs or Load
 * scenario). `fresh` starts the tabs' results again, as a load does: they were of other inputs.
 */
export function plannerSnapshot(): (fresh?: boolean) => void {
  const { same, slot, form, other, withdraw, withdrawOther, contents, compare, follows } =
    usePlannerStore.getState();
  const homes = usePlannerHomeStore.getState();
  const home = { slot: homes.slot, home: homes.home, other: homes.other };
  return (fresh = false) => {
    // What follows Settings › Planner takes its value now, not the one of then (DEF8).
    usePlannerStore.setState((s) =>
      followed(
        {
          ...s,
          ...{ same, slot, form, other, withdraw, withdrawOther, contents, compare, follows },
          loads: s.loads + (fresh ? 1 : 0),
        },
        useSettingsStore.getState().planner,
      ),
    );
    usePlannerHomeStore.setState(home);
  };
}

/** Makes a change to the tabs' inputs, with a toast that undoes it; `snapshot` takes them as
 *  they are and returns how to put them back (the Equity tab has its own, DEF9). */
export function undoable(
  message: string,
  change: () => void,
  snapshot: () => () => void = plannerSnapshot,
): void {
  const restore = snapshot();
  change();
  useUiStore.getState().showToast(message, restore);
}

/** Reset the tab's inputs, asked first under Settings › General › Confirm: Always (DEF3). */
export function resetInputs(reset: () => void, snapshot?: () => () => void): void {
  askFirst({
    title: 'Reset the inputs?',
    message: 'The defaults come back; Undo in the next message puts yours back.',
    confirmLabel: 'Reset inputs',
    run: () => {
      undoable('Inputs reset', reset, snapshot);
    },
  });
}
