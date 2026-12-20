import type { TaxPresets } from '../api/planner.ts';
import {
  DEFAULT_HOME,
  sanitizeHome,
  savedKey,
  usePlannerHomeStore,
} from '../store/plannerHomeStore.ts';
import {
  DEFAULT_FORM,
  DEFAULT_WITHDRAW,
  formsOf,
  readSame,
  sanitizePersisted,
  usePlannerStore,
} from '../store/plannerStore.ts';
import { TAX_PRESETS } from '../test/plannerHomeBody.ts';
import { applyScenario, captureScenario, parseScenarioState } from './scenarioState.ts';

const PRESETS = TAX_PRESETS as TaxPresets;
const MINE = [{ up_to: null, rate_pct: 6 }];

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null), same: readSame(false) });
  usePlannerHomeStore.setState({ ...sanitizeHome(null) });
});

describe('a saved scenario', () => {
  it('holds both options, what each contains and the comparison’s settings', () => {
    usePlannerStore.getState().update({ end: '2030-01-01' });
    usePlannerStore.getState().setContents('b', { home: true });
    usePlannerStore.getState().setCompare({ discount: 20 });
    usePlannerHomeStore.getState().swap('b');
    usePlannerHomeStore.getState().update({ price: 3_000_000 });
    const state = captureScenario(PRESETS);
    expect([state.version, state.same.b]).toEqual([3, false]);
    expect([state.market.a.end, state.market.b.end]).toEqual(['2030-01-01', DEFAULT_FORM.end]);
    expect([state.home.a.price, state.home.b.price]).toEqual([DEFAULT_HOME.price, 3_000_000]);
    expect(state.contents.b).toEqual({ home: true, deposits: false });
    expect(state.compare.discount).toBe(20);
  });

  it('carries its tax tables themselves, not their names', () => {
    usePlannerHomeStore.getState().savePurchaseTax('Mine', MINE);
    const state = captureScenario(PRESETS);
    // The saved table can be edited or deleted later: the scenario keeps what it was run with.
    expect(state.home.a.purchaseTax).toEqual({ preset: savedKey('Mine'), edited: MINE });
    // A built-in table is named only, so a loaded scenario does not read as changed.
    expect(state.home.a.betterment).toEqual(DEFAULT_HOME.betterment);
    expect(state.home.b.purchaseTax).toEqual(DEFAULT_HOME.purchaseTax);
    const edited = { preset: 'single_home_2026', edited: MINE };
    usePlannerHomeStore.getState().update({ purchaseTax: edited });
    expect(captureScenario(PRESETS).home.a.purchaseTax).toEqual(edited);
  });

  it('comes back as it was saved, through JSON, with option A in front', () => {
    usePlannerStore.getState().swap('b');
    usePlannerStore.getState().update({ useFx: false });
    usePlannerHomeStore.getState().swap('b');
    usePlannerHomeStore.getState().update({ price: 3_000_000 });
    const saved: unknown = JSON.parse(JSON.stringify(captureScenario(PRESETS)));
    usePlannerStore.setState({ ...sanitizePersisted(null) });
    usePlannerHomeStore.setState({ ...sanitizeHome(null) });

    applyScenario(parseScenarioState(saved));
    const market = usePlannerStore.getState();
    const home = usePlannerHomeStore.getState();
    expect([market.same.b, market.slot, home.slot]).toEqual([false, 'a', 'a']);
    expect([market.form.useFx, market.other.useFx]).toEqual([true, false]);
    expect([home.home.price, home.other.price]).toEqual([DEFAULT_HOME.price, 3_000_000]);
  });

  it('holds both options’ Withdraw settings, and brings them back with option A in front', () => {
    const store = usePlannerStore.getState();
    store.setWithdraw({ amount: 7_000 });
    store.copyFromA('b');
    store.setSame('b', false);
    store.swap('b');
    store.setWithdraw({ rule: 'percent', percent: 5 });
    const saved: unknown = JSON.parse(JSON.stringify(captureScenario(PRESETS)));
    usePlannerStore.setState({ ...sanitizePersisted(null) });
    // Loaded with option B on screen: the slot goes to A, and each option gets its own.
    usePlannerStore.getState().copyFromA('b');
    usePlannerStore.getState().setSame('b', false);
    usePlannerStore.getState().swap('b');
    applyScenario(parseScenarioState(saved));
    const state = usePlannerStore.getState();
    expect(state.slot).toBe('a');
    expect([state.withdraw.amount, state.withdraw.rule]).toEqual([7_000, 'fixed']);
    expect([state.withdrawOther.rule, state.withdrawOther.percent]).toEqual(['percent', 5]);
  });

  it('takes a damaged Withdraw entry for a missing one', () => {
    const saved = captureScenario(PRESETS);
    for (const withdraw of [{}, [], { a: 1, b: null }]) {
      expect(parseScenarioState({ ...saved, withdraw }).withdraw).toBeUndefined();
    }
  });

  it('reads stored Withdraw settings field by field', () => {
    const saved = captureScenario(PRESETS);
    const odd = { ...saved, withdraw: { a: { rule: 'monthly', years: 20 }, b: { capital: -1 } } };
    const state = parseScenarioState(JSON.parse(JSON.stringify(odd)));
    expect(state.withdraw?.a).toEqual({ ...DEFAULT_WITHDRAW, years: 20 });
    expect(state.withdraw?.b).toEqual(DEFAULT_WITHDRAW);
  });

  it('leaves the Withdraw settings on screen alone when a scenario saved before them is loaded', () => {
    const before: Partial<ReturnType<typeof captureScenario>> = captureScenario(PRESETS);
    delete before.withdraw;
    const store = usePlannerStore.getState();
    store.copyFromA('b');
    store.setSame('b', false);
    store.setWithdraw({ amount: 4_500 });
    store.swap('b');
    store.setWithdraw({ amount: 8_000 });
    // Loaded with option B on screen: the slot goes to A, and the two keep their own settings.
    applyScenario(parseScenarioState(JSON.parse(JSON.stringify(before))));
    const state = usePlannerStore.getState();
    expect([state.slot, state.withdraw.amount, state.withdrawOther.amount]).toEqual([
      'a',
      4_500,
      8_000,
    ]);
  });

  it('holds option A twice while option B is the same as it', () => {
    usePlannerStore.setState({ same: readSame(true), other: { ...DEFAULT_FORM, useFx: false } });
    usePlannerHomeStore.setState({ other: { ...DEFAULT_HOME, price: 3_000_000 } });
    const state = captureScenario(PRESETS);
    expect([state.same.b, state.market.b.useFx, state.home.b.price]).toEqual([
      true,
      true,
      DEFAULT_HOME.price,
    ]);
    expect(state.withdraw?.b).toEqual(state.withdraw?.a);
    usePlannerStore.setState({ same: readSame(false) });
    applyScenario(parseScenarioState(JSON.parse(JSON.stringify(state))));
    expect(usePlannerStore.getState().same.b).toBe(true);
  });

  it("reads a scenario of version 1 with two apartments as it computed then: B sold on A's day", () => {
    const state = captureScenario(PRESETS);
    const old = {
      ...state,
      version: 1,
      same: false,
      contents: { a: { home: true, deposits: false }, b: { home: true, deposits: false } },
      home: {
        a: { ...state.home.a, end: '2035-03-01' },
        b: { ...state.home.b, end: '2025-01-15' },
      },
    };
    const read = parseScenarioState(JSON.parse(JSON.stringify(old)));
    expect(read.version).toBe(3);
    expect(read.home.b.end).toBe('2035-03-01');
    // One apartment: its own date was always used.
    const one = { ...old, contents: { a: { home: false, deposits: true }, b: old.contents.b } };
    expect(parseScenarioState(JSON.parse(JSON.stringify(one))).home.b.end).toBe('2025-01-15');
  });

  it('reads a scenario of version 2 as exactly its two options, C and D as option A (TY7)', () => {
    const state = captureScenario(PRESETS);
    const old = {
      version: 2,
      same: false,
      market: { a: state.market.a, b: { ...state.market.b, useFx: false } },
      home: { a: state.home.a, b: { ...state.home.b, price: 3_000_000 } },
      contents: { a: state.contents.a, b: state.contents.b },
      compare: { ...state.compare, pair: undefined },
    };
    const read = parseScenarioState(JSON.parse(JSON.stringify(old)));
    expect([read.version, read.count, read.compare.pair]).toEqual([3, 2, ['a', 'b']]);
    expect(read.same).toEqual({ a: false, b: false, c: true, d: true });
    expect([read.market.b.useFx, read.home.b.price]).toEqual([false, 3_000_000]);
    expect([read.market.c, read.market.d, read.home.c]).toEqual([
      state.market.a,
      state.market.a,
      state.home.a,
    ]);
    applyScenario(read);
    const market = usePlannerStore.getState();
    expect([market.count, market.same.b, market.other.useFx]).toEqual([2, false, false]);
  });

  it('keeps a third and a fourth option, the pair and the count through JSON (TY7)', () => {
    const { setCount, swap, update, setSame, setCompare } = usePlannerStore.getState();
    setCount(4);
    setSame('c', false);
    swap('c');
    update({ useFx: false });
    setCompare({ pair: ['b', 'c'] });
    const saved: unknown = JSON.parse(JSON.stringify(captureScenario(PRESETS)));
    usePlannerStore.setState({ ...sanitizePersisted(null) });
    applyScenario(parseScenarioState(saved));
    const market = usePlannerStore.getState();
    expect([market.count, market.slot, market.compare.pair]).toEqual([4, 'a', ['b', 'c']]);
    expect([market.same.c, market.same.d]).toEqual([false, true]);
    expect(formsOf(market).c.useFx).toBe(false);
    expect(formsOf(market).d.useFx).toBe(DEFAULT_FORM.useFx);
  });

  it('refuses what is not a scenario of this version', () => {
    const state = captureScenario(PRESETS);
    expect(() => parseScenarioState({ ...state, version: 4 })).toThrow(/newer version/);
    expect(() => parseScenarioState({ version: 3 })).toThrow(/not a planner scenario/);
    expect(() => parseScenarioState({ ...state, market: { a: state.market.a } })).toThrow(
      /not a planner scenario/,
    );
    expect(() => parseScenarioState(null)).toThrow(/not a planner scenario/);
  });
});
