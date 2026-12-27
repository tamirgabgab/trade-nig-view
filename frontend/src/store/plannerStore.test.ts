import openapi from '../api/openapi.json?raw';
import {
  DEFAULT_FORM,
  DEFAULT_WITHDRAW,
  formsOf,
  linked,
  perSlot,
  readForm,
  readSame,
  sanitizePersisted,
  SLOTS,
  type Slot,
  toMarketRequest,
  toRequest,
  usePlannerStore,
  type PlannerForm,
  withdrawsOf,
} from './plannerStore.ts';
import { useIssuerStore } from './issuerStore.ts';
import { MARKET_DATA_DEFAULTS } from './dataSettings.ts';
import { DEFAULT_WORLDS } from '../planner/worlds.ts';
import { useSettingsStore } from './settingsStore.ts';
import { LOSS_MODES } from './taxSettings.ts';

describe('toRequest', () => {
  it('maps the form to the API body, in the API’s units', () => {
    const form: PlannerForm = {
      ...DEFAULT_FORM,
      assets: [
        { symbol: ' spy ', weight: 60, currency: 'USD', dividendYield: 0 },
        { symbol: '', weight: 10, currency: 'USD', dividendYield: 0 },
        { symbol: '^GSPC', weight: 40, currency: 'USD', dividendYield: 1.8, withheld: 25 },
      ],
      deposits: [
        { date: '2020-01-02', amount: 5000, time: '17:30' },
        { date: '', amount: 100, time: '' },
        { date: '2020-06-01', amount: 2000, time: '' },
      ],
      fees: { deposit: 0.1, buy: 0.2, sell: 0.3, management: 0.4, monthly: 15 },
      fill: { mode: 'estimated', granularity: 'fine', random: true },
    };
    const request = toRequest(form);
    expect(request.assets).toEqual([
      {
        symbol: 'SPY',
        weight: 60,
        currency: 'USD',
        dividend_yield_pct: 0,
        withheld_abroad_pct: 0,
      },
      {
        symbol: '^GSPC',
        weight: 40,
        currency: 'USD',
        dividend_yield_pct: 1.8,
        withheld_abroad_pct: 25,
      },
    ]);
    expect(request.deposits).toEqual([
      { date: '2020-01-02', amount: 5000, time: '17:30' },
      { date: '2020-06-01', amount: 2000, time: null },
    ]);
    expect(request.fees).toEqual({
      deposit_pct: 0.1,
      buy_pct: 0.2,
      sell_pct: 0.3,
      management_pct: 0.4,
      monthly_fee: 15,
    });
    expect(request.fill).toEqual({ mode: 'estimated', granularity: 'fine', seed: 1 });
    expect(request.inflation.seed).toBeNull();
    expect(request.timezone).toBe('Asia/Jerusalem');
    expect(request.recurring?.[0]).toEqual({
      start: '2015-02-01',
      amount: 1500,
      every_months: 1,
      count: 119,
      indexed: false,
    });
  });

  it('rebalances every year only when it taxes every year', () => {
    const taxes = { ...DEFAULT_FORM.taxes, rebalance: true, shield: true };
    expect(toRequest({ ...DEFAULT_FORM, taxes }).taxes).toEqual({
      gains_pct: 25,
      dividend_pct: 25,
      base: 'nominal',
      timing: 'end',
      rebalance: false,
      shield: true,
      losses: LOSS_MODES.law,
    });
    const yearly = toRequest({ ...DEFAULT_FORM, taxes: { ...taxes, timing: 'yearly' } });
    expect(yearly.taxes).toMatchObject({ timing: 'yearly', rebalance: true });
  });

  it('asks for the savings vehicles only when they are on, with the backend’s presets', () => {
    expect(toMarketRequest(DEFAULT_FORM).vehicles).toBeNull();
    const on = toMarketRequest({
      ...DEFAULT_FORM,
      vehicles: { ...DEFAULT_FORM.vehicles, on: true },
    });
    // The presets are the backend's request defaults, from its OpenAPI document.
    const spec = JSON.parse(openapi) as {
      components: { schemas: { VehiclesIn: { properties: Record<string, { default: unknown }> } } };
    };
    const { properties } = spec.components.schemas.VehiclesIn;
    expect(on.vehicles).toEqual({
      study_fund: properties['study_fund']?.default,
      provident_fund: properties['provident_fund']?.default,
      study_nominal: false,
    });
  });
});

describe('toMarketRequest’s deposit rule (TY4)', () => {
  const yearly = { ...DEFAULT_FORM.taxes, timing: 'yearly' as const };

  it('sends none as typed, and Compare’s request never has one', () => {
    expect(toMarketRequest(DEFAULT_FORM)).toMatchObject({ deposit_rule: null, glide: null });
    const dip: PlannerForm = { ...DEFAULT_FORM, rule: { ...DEFAULT_FORM.rule, kind: 'dip' } };
    expect(toRequest(dip)).not.toHaveProperty('deposit_rule');
    expect(toMarketRequest(dip).deposit_rule).toEqual({
      kind: 'dip',
      return_pct: 5,
      real: true,
      most_times: 3,
      sell: false,
      fall_pct: 10,
      share_pct: 100,
      spread_pct: 0.5,
      interest_tax_pct: 15,
    });
  });

  it('sells above the path only with the tax by year', () => {
    const rule = { ...DEFAULT_FORM.rule, kind: 'value_averaging' as const, sell: true };
    expect(toMarketRequest({ ...DEFAULT_FORM, rule }).deposit_rule?.sell).toBe(false);
    expect(toMarketRequest({ ...DEFAULT_FORM, rule, taxes: yearly }).deposit_rule?.sell).toBe(true);
  });

  it('glides to each named asset’s sale-day weight, its weight now when it has none', () => {
    const form: PlannerForm = {
      ...DEFAULT_FORM,
      assets: [
        { symbol: 'SPY', weight: 60, currency: 'USD', dividendYield: 0, glide: 20 },
        { symbol: ' ', weight: 5, currency: 'USD', dividendYield: 0, glide: 99 },
        { symbol: 'TLT', weight: 40, currency: 'USD', dividendYield: 0 },
      ],
      rule: { ...DEFAULT_FORM.rule, glide: true, steps: true },
    };
    expect(toMarketRequest(form)).toMatchObject({
      deposit_rule: null,
      glide: { weights: [20, 40], steps: true },
    });
  });

  it('has the backend’s defaults', () => {
    const spec = JSON.parse(openapi) as {
      components: {
        schemas: { DepositRuleIn: { properties: Record<string, { default: unknown }> } };
      };
    };
    const defaults = Object.fromEntries(
      Object.entries(spec.components.schemas.DepositRuleIn.properties).map(([k, v]) => [
        k,
        v.default,
      ]),
    );
    const rule = { ...DEFAULT_FORM.rule, kind: 'value_averaging' as const };
    expect(toMarketRequest({ ...DEFAULT_FORM, rule }).deposit_rule).toEqual({
      ...defaults,
      kind: 'value_averaging',
    });
  });
});

describe('sanitizePersisted', () => {
  it('keeps a saved form and drops anything else', () => {
    const saved = { form: { ...DEFAULT_FORM, end: '2030-01-01' } };
    expect(sanitizePersisted(saved).form.end).toBe('2030-01-01');
    expect(sanitizePersisted(null).form).toBe(DEFAULT_FORM);
    expect(sanitizePersisted({ form: { assets: 'SPY' } }).form).toBe(DEFAULT_FORM);
    // A form saved before a section existed.
    const older: Record<string, unknown> = { ...DEFAULT_FORM };
    delete older['fees'];
    expect(sanitizePersisted({ form: older }).form).toBe(DEFAULT_FORM);
  });

  it('taxes a form saved before the tax by year at the sale', () => {
    const taxes = { gains: 30, dividend: 25, base: 'real' };
    const form = sanitizePersisted({ form: { ...DEFAULT_FORM, taxes } }).form;
    expect(form.taxes).toEqual({ ...DEFAULT_FORM.taxes, gains: 30, base: 'real' });
    const odd = { ...DEFAULT_FORM.taxes, base: 'other', timing: 'often' };
    expect(sanitizePersisted({ form: { ...DEFAULT_FORM, taxes: odd } }).form.taxes).toEqual(
      DEFAULT_FORM.taxes,
    );
  });

  it('loads a form saved before the savings vehicles with them off', () => {
    const older: Record<string, unknown> = { ...DEFAULT_FORM, end: '2030-01-01' };
    delete older['vehicles'];
    const form = sanitizePersisted({ form: older }).form;
    expect(form.end).toBe('2030-01-01');
    expect(form.vehicles).toEqual(DEFAULT_FORM.vehicles);
  });

  it('loads a form saved before the deposit rules buying as typed, and mends a bad kind', () => {
    const older: Record<string, unknown> = { ...DEFAULT_FORM, end: '2030-01-01' };
    delete older['rule'];
    const form = sanitizePersisted({ form: older }).form;
    expect(form.end).toBe('2030-01-01');
    expect(form.rule).toEqual(DEFAULT_FORM.rule);
    const bad = {
      ...DEFAULT_FORM,
      rule: { ...DEFAULT_FORM.rule, kind: 'martingale', fallPct: 20 },
    };
    expect(sanitizePersisted({ form: bad }).form.rule).toEqual({
      ...DEFAULT_FORM.rule,
      fallPct: 20,
    });
  });

  it('loads a form saved before the goal (CR3) with none, and mends a bad one', () => {
    const older: Record<string, unknown> = { ...DEFAULT_FORM };
    delete older['goal'];
    expect(readForm(older)?.goal).toBe(0);
    expect(readForm({ ...DEFAULT_FORM, goal: 900_000 })?.goal).toBe(900_000);
    expect(readForm({ ...DEFAULT_FORM, goal: 'much' })?.goal).toBe(0);
  });

  it('loads a form saved before DEF5 whole, with no dollar source of its own', () => {
    const older: Record<string, unknown> = { ...DEFAULT_FORM, end: '2030-01-01' };
    delete older['fxSource'];
    const form = sanitizePersisted({ form: older }).form;
    expect(form.end).toBe('2030-01-01');
    expect(form.fxSource).toBeNull();
    // Its request reads as before DEF5: the backend's old source, so its numbers stay.
    expect(toRequest(form)).not.toHaveProperty('fx_source');
    usePlannerStore.setState({ form });
    usePlannerStore.getState().update({ end: '2031-01-01' });
    expect(usePlannerStore.getState().form.fxSource).toBeNull();
  });

  it('a fresh form follows Settings’ dollar source until its first edit (DEF5)', () => {
    expect(DEFAULT_FORM.fxSource).toBe('settings');
    useSettingsStore.setState({ marketData: { ...MARKET_DATA_DEFAULTS, fx_source: 'yahoo' } });
    expect(toRequest(DEFAULT_FORM).fx_source).toBe('yahoo');
    usePlannerStore.setState({ form: DEFAULT_FORM });
    usePlannerStore.getState().update({ end: '2031-01-01' });
    useSettingsStore.setState({ marketData: MARKET_DATA_DEFAULTS });
    expect(usePlannerStore.getState().form.fxSource).toBe('yahoo');
    expect(toRequest(usePlannerStore.getState().form).fx_source).toBe('yahoo');
    expect(toRequest(DEFAULT_FORM).fx_source).toBe('boi');
    usePlannerStore.setState({ form: DEFAULT_FORM });
  });

  it('an edit of the withdrawals alone takes the dollar source too (DEF5)', () => {
    usePlannerStore.setState({ form: DEFAULT_FORM });
    useSettingsStore.setState({ marketData: { ...MARKET_DATA_DEFAULTS, fx_source: 'yahoo' } });
    usePlannerStore.getState().setWithdraw({});
    useSettingsStore.setState({ marketData: MARKET_DATA_DEFAULTS });
    expect(usePlannerStore.getState().form.fxSource).toBe('yahoo');
    usePlannerStore.setState({ form: DEFAULT_FORM });
  });

  it('moves a provident fund saved at the old default ceiling to the official one', () => {
    const at = (ceiling: number) => {
      const provident = { ...DEFAULT_FORM.vehicles.provident, ceiling };
      const vehicles = { ...DEFAULT_FORM.vehicles, provident };
      return sanitizePersisted({ form: { ...DEFAULT_FORM, vehicles } }).form.vehicles.provident;
    };
    expect(at(83_641).ceiling).toBe(81_711);
    // A ceiling the user typed stays.
    expect(at(90_000).ceiling).toBe(90_000);
  });
});

describe('two options', () => {
  const B: PlannerForm = { ...DEFAULT_FORM, end: '2031-01-02', useFx: false };

  beforeEach(() => {
    usePlannerStore.setState({ ...sanitizePersisted(null) });
  });

  it('edits the active option and keeps the other as it is', () => {
    const { update, swap } = usePlannerStore.getState();
    update({ end: '2030-01-01' });
    swap('b');
    expect(usePlannerStore.getState().slot).toBe('b');
    expect(usePlannerStore.getState().form.end).toBe(DEFAULT_FORM.end);
    update({ useFx: false });
    const { a, b } = formsOf(usePlannerStore.getState());
    expect([a.end, a.useFx, b.end, b.useFx]).toEqual(['2030-01-01', true, DEFAULT_FORM.end, false]);
    swap('b'); // already there: nothing moves
    expect(formsOf(usePlannerStore.getState()).a.end).toBe('2030-01-01');
    swap('a');
    expect(usePlannerStore.getState().form.end).toBe('2030-01-01');
  });

  it('keeps one inflation for both options', () => {
    const inflation = { ...DEFAULT_FORM.inflation, mean: 4 };
    usePlannerStore.getState().update({ inflation });
    const { a, b } = formsOf(usePlannerStore.getState());
    expect([a.inflation.mean, b.inflation.mean]).toEqual([4, 4]);
  });

  it('copies the active option over the other, and resets only the active one', () => {
    usePlannerStore.setState({ form: B });
    usePlannerStore.getState().copyFromA('b');
    expect(formsOf(usePlannerStore.getState()).b).toEqual(B);
    // The inflation is shared: a reset takes it back to its default in both options.
    usePlannerStore.getState().update({ inflation: { ...DEFAULT_FORM.inflation, mean: 6 } });
    usePlannerStore.getState().reset();
    const { a, b } = formsOf(usePlannerStore.getState());
    expect([a, b]).toEqual([DEFAULT_FORM, B]);
  });

  it('says what each option contains, and holds the comparison’s settings', () => {
    const { setContents, setCompare } = usePlannerStore.getState();
    expect(usePlannerStore.getState().contents).toEqual({
      a: { home: true, deposits: false },
      b: { home: false, deposits: false },
      c: { home: true, deposits: true },
      d: { home: false, deposits: true },
    });
    setContents('b', { deposits: true });
    setCompare({ discount: 15 });
    const state = usePlannerStore.getState();
    expect(state.contents.b).toEqual({ home: false, deposits: true });
    expect([state.compare.discount, state.compare.followRates, state.compare.step]).toEqual([
      15,
      true,
      1,
    ]);
    expect(state.compare.simulation.runs).toBe(1000);
  });

  it('starts with option B the same as option A, a comparison reading A twice', () => {
    const state = usePlannerStore.getState();
    expect(state.same.b).toBe(true);
    usePlannerStore.setState({ other: B });
    const forms = formsOf(usePlannerStore.getState());
    expect(linked(readSame(true), forms)).toMatchObject({ a: DEFAULT_FORM, b: DEFAULT_FORM });
    expect(linked(readSame(false), forms)).toMatchObject({ a: DEFAULT_FORM, b: B });
    state.setSame('b', false);
    expect(usePlannerStore.getState().same.b).toBe(false);
  });

  it('reads a form saved before there were two options as option A, with B the same', () => {
    const old = sanitizePersisted({ form: B });
    expect([old.same.b, old.slot, old.form, old.other]).toEqual([true, 'a', B, B]);
    expect(old.contents.a).toEqual({ home: true, deposits: false });
    expect(old.compare.discount).toBe(10);
  });

  it('keeps every good part of a saved state and replaces only what is damaged', () => {
    const kept = sanitizePersisted({
      same: false,
      slot: 'b',
      form: B,
      other: 'broken',
      contents: { a: { home: false, deposits: true }, b: 7 },
      compare: { discount: 25, step: 'x' },
    });
    expect([kept.slot, kept.form, kept.other]).toEqual(['b', B, DEFAULT_FORM]);
    expect(kept.contents).toMatchObject({
      a: { home: false, deposits: true },
      b: { home: false, deposits: false },
    });
    expect([kept.compare.discount, kept.compare.step]).toEqual([25, 1]);
    expect(sanitizePersisted({ slot: 'c', form: B }).slot).toBe('a');
    // While the two are the same, option A is the one on screen: B's form goes aside.
    const same = sanitizePersisted({ slot: 'b', form: B, other: DEFAULT_FORM });
    expect([same.same.b, same.slot, same.form, same.other]).toEqual([true, 'a', DEFAULT_FORM, B]);
  });
});

describe('up to four options (TY7)', () => {
  const B: PlannerForm = { ...DEFAULT_FORM, end: '2031-01-02', useFx: false };

  beforeEach(() => {
    usePlannerStore.setState({ ...sanitizePersisted(null) });
  });

  it('switches between them in any order without moving a form', () => {
    const { setCount, update, swap } = usePlannerStore.getState();
    setCount(4);
    // Each option its own end date, typed while it is on screen.
    const ends: Record<Slot, string> = {
      a: '2030-01-01',
      b: '2031-01-01',
      c: '2032-01-01',
      d: '2033-01-01',
    };
    for (const slot of SLOTS) {
      swap(slot);
      update({ end: ends[slot] });
    }
    const walk: Slot[] = ['b', 'd', 'a', 'c', 'c', 'b', 'a', 'd', 'b', 'c', 'a'];
    for (const slot of walk) {
      swap(slot);
      const state = usePlannerStore.getState();
      expect(state.slot).toBe(slot);
      expect(state.form.end).toBe(ends[slot]);
      expect(perSlot((each) => formsOf(state)[each].end)).toEqual(ends);
    }
    // An edit reaches the option on screen alone.
    swap('c');
    update({ useFx: false });
    const forms = formsOf(usePlannerStore.getState());
    expect(SLOTS.map((slot) => forms[slot].useFx)).toEqual([true, true, false, true]);
  });

  it('adds an option as the same as A, with its own contents, and removes the last', () => {
    const { setCount, setCompare } = usePlannerStore.getState();
    setCount(3);
    let state = usePlannerStore.getState();
    expect([state.count, state.same.c, state.contents.c]).toEqual([
      3,
      true,
      { home: true, deposits: true },
    ]);
    setCompare({ pair: ['a', 'c'] });
    setCount(2);
    state = usePlannerStore.getState();
    // The pair cannot name an option no longer compared: back to A and B.
    expect([state.count, state.compare.pair]).toEqual([2, ['a', 'b']]);
  });

  it('copies option A into any option, and each one is the same as A on its own', () => {
    usePlannerStore.setState({ form: B });
    const { setCount, copyFromA, setSame } = usePlannerStore.getState();
    setCount(4);
    copyFromA('d');
    setSame('d', false);
    const state = usePlannerStore.getState();
    expect(formsOf(state).d).toEqual(B);
    expect(formsOf(state).c).toEqual(DEFAULT_FORM);
    expect(state.same).toEqual({ a: false, b: true, c: true, d: false });
    // Option A is never "the same as A".
    setSame('a', true);
    expect(usePlannerStore.getState().same.a).toBe(false);
  });

  it('keeps one inflation for every option, parked ones too', () => {
    usePlannerStore.getState().setCount(4);
    usePlannerStore.getState().update({ inflation: { ...DEFAULT_FORM.inflation, mean: 4 } });
    const forms = formsOf(usePlannerStore.getState());
    expect(SLOTS.map((slot) => forms[slot].inflation.mean)).toEqual([4, 4, 4, 4]);
  });

  it('reads what it stores, and mends a count, a pair or a shown option it cannot hold', () => {
    const { setCount, swap, setSame, setCompare } = usePlannerStore.getState();
    setCount(3);
    setSame('c', false);
    swap('c');
    setCompare({ pair: ['b', 'c'] });
    const state = usePlannerStore.getState();
    const read = sanitizePersisted(JSON.parse(JSON.stringify(state)));
    expect([read.count, read.slot, read.compare.pair, read.same.c]).toEqual([
      3,
      'c',
      ['b', 'c'],
      false,
    ]);
    expect(formsOf(read)).toEqual(formsOf(state));
    const odd = sanitizePersisted({ ...state, count: 7, slot: 'd', compare: { pair: ['c', 'c'] } });
    expect([odd.count, odd.slot, odd.compare.pair]).toEqual([2, 'a', ['a', 'b']]);
  });
});

describe('the one-time upgrade of a stored planner', () => {
  it('reads a version-1 entry from the browser as option A, with option B the same', async () => {
    const old: PlannerForm = { ...DEFAULT_FORM, end: '2031-01-02', useFx: false };
    localStorage.setItem('chartlab.planner', JSON.stringify({ state: { form: old }, version: 1 }));
    await usePlannerStore.persist.rehydrate();
    const state = usePlannerStore.getState();
    expect([state.same.b, state.slot, state.form, state.other]).toEqual([true, 'a', old, old]);
    expect(state.contents.a).toEqual({ home: true, deposits: false });
    // What is written back is the new shape: the next load needs no upgrade.
    const stored = JSON.parse(localStorage.getItem('chartlab.planner') ?? '{}') as {
      version: number;
      state: { same: Record<string, boolean>; other: PlannerForm };
    };
    expect([stored.version, stored.state.same.b, stored.state.other.end]).toEqual([
      4,
      true,
      '2031-01-02',
    ]);
  });
});

describe('a planner stored before TY7', () => {
  it('loads a version-3 entry as exactly its two options, C and D as option A', async () => {
    const B: PlannerForm = { ...DEFAULT_FORM, end: '2031-01-02', useFx: false };
    const before = sanitizePersisted(null);
    // Option B on screen: its form is the one shown, A's the other.
    const stored: Record<string, unknown> = { ...before, slot: 'b', same: false, form: B };
    delete stored['count'];
    delete stored['parked'];
    localStorage.setItem('chartlab.planner', JSON.stringify({ state: stored, version: 3 }));
    await usePlannerStore.persist.rehydrate();
    const state = usePlannerStore.getState();
    expect([state.count, state.slot, state.compare.pair]).toEqual([2, 'b', ['a', 'b']]);
    expect(state.same).toEqual({ a: false, b: false, c: true, d: true });
    const forms = formsOf(state);
    expect([forms.b, forms.c, forms.d]).toEqual([B, DEFAULT_FORM, DEFAULT_FORM]);
  });
});

describe('the Withdraw tab’s settings', () => {
  it('start from the defaults and change part by part', () => {
    usePlannerStore.setState({ ...sanitizePersisted(null) });
    expect(usePlannerStore.getState().withdraw).toEqual(DEFAULT_WITHDRAW);
    expect(DEFAULT_WITHDRAW).toMatchObject({ returns: 'mix', costShare: 50, rule: 'fixed' });
    usePlannerStore.getState().setWithdraw({ rule: 'percent', percent: 6 });
    expect(usePlannerStore.getState().withdraw).toEqual({
      ...DEFAULT_WITHDRAW,
      rule: 'percent',
      percent: 6,
    });
  });

  it('read a stored purchase day, and none from a plan stored before it or a damaged one', () => {
    const read = (bought?: unknown) => {
      const { withdraw } = sanitizePersisted({ withdraw: { bought, retire: { bought } } });
      return [withdraw.bought, withdraw.retire.bought];
    };
    expect(read()).toEqual(['', '']);
    expect(read('2012-05-01')).toEqual(['2012-05-01', '2012-05-01']);
    expect(read('soon')).toEqual(['', '']);
  });

  it('come with their defaults into a planner stored before the tab existed', async () => {
    const before = sanitizePersisted(null);
    const stored: Record<string, unknown> = { ...before, slot: 'a', same: false };
    delete stored['withdraw'];
    const compare = { ...before.compare, discount: 25 };
    localStorage.setItem(
      'chartlab.planner',
      JSON.stringify({ state: { ...stored, compare }, version: 2 }),
    );
    await usePlannerStore.persist.rehydrate();
    const state = usePlannerStore.getState();
    expect(state.withdraw).toEqual(DEFAULT_WITHDRAW);
    expect([state.same.b, state.compare.discount]).toEqual([false, 25]);
    // A damaged part falls back alone.
    expect(sanitizePersisted({ withdraw: { capital: 'x', years: 30 } }).withdraw).toEqual({
      ...DEFAULT_WITHDRAW,
      years: 30,
    });
    // So does a value of the right kind that the tab could not show or send.
    const odd = { rule: 'monthly', returns: 'bonds', years: 0, start: 'soon', percent: 6 };
    expect(sanitizePersisted({ withdraw: odd }).withdraw).toEqual({
      ...DEFAULT_WITHDRAW,
      percent: 6,
    });
    // A target rule's fields (TY1): a negative least is kept, a negative cap is not.
    const target = { rule: 'target', target: 900_000, least: -2_000, cap: -1, monthly: true };
    expect(sanitizePersisted({ withdraw: target }).withdraw).toEqual({
      ...DEFAULT_WITHDRAW,
      rule: 'target',
      target: 900_000,
      least: -2_000,
      monthly: true,
    });
    // The rules of TY2 and the needs of TY3: a stored one stays, a damaged field does not.
    const vpw = { rule: 'vpw', realReturn: 2, bequest: -1, fall: 150, rise: 3 };
    expect(sanitizePersisted({ withdraw: vpw }).withdraw).toEqual({
      ...DEFAULT_WITHDRAW,
      rule: 'vpw',
      realReturn: 2,
      rise: 3,
    });
    const event = { kind: 'spend', amount: 80_000, on: '2031-05-01', every: 0, label: 'Car' };
    const needs = {
      pension: 4_000,
      pensionAge: 200,
      extra: 1,
      events: [event, { ...event, kind: 'gift' }, { ...event, on: 'later' }, 'text'],
    };
    expect(sanitizePersisted({ withdraw: { needs } }).withdraw.needs).toEqual({
      pension: 4_000,
      pensionAge: 67,
      extra: 1,
      events: [event],
    });
    expect(
      sanitizePersisted({ withdraw: { needs: { events: 'x' } } }).withdraw.needs.events,
    ).toEqual([]);
  });

  it('are each option’s own: they swap, copy and come back with the forms', () => {
    usePlannerStore.setState({ ...sanitizePersisted(null) });
    const store = usePlannerStore.getState();
    expect(DEFAULT_WITHDRAW.source).toBe('capital');
    // Option B starts as a copy of option A, as its forms do.
    store.setWithdraw({ amount: 7_000 });
    store.copyFromA('b');
    store.setSame('b', false);
    store.swap('b');
    store.setWithdraw({ rule: 'percent' });
    let state = usePlannerStore.getState();
    expect([state.withdraw.amount, state.withdraw.rule]).toEqual([7_000, 'percent']);
    expect(withdrawsOf(state).a.rule).toBe('fixed');
    store.swap('a');
    state = usePlannerStore.getState();
    expect([state.withdraw.rule, state.withdrawOther.rule]).toEqual(['fixed', 'percent']);
    // A state stored before the two had settings of their own: both get the one stored.
    const before = sanitizePersisted({ withdraw: { ...DEFAULT_WITHDRAW, years: 20 } });
    expect([before.withdraw.years, before.withdrawOther.years]).toEqual([20, 20]);
    expect(sanitizePersisted({ withdraw: { source: 'gift' } }).withdraw.source).toBe('capital');
  });

  it('read the simulation settings part by part', () => {
    expect(DEFAULT_WITHDRAW.many).toEqual({
      ...DEFAULT_WORLDS,
      method: 'bootstrap',
      runs: 1000,
      seed: 1,
      block: 12,
      estimate: true,
      mean: 5,
      sd: 15,
      sustain: 95,
      solveCapital: false,
      risk: {
        windows: true,
        bootstrap: true,
        stationary: true,
        iid: true,
        monte_carlo: true,
        families: true,
        regimes: true,
      },
    });
    // Settings stored before the studies existed.
    const before = { ...DEFAULT_WITHDRAW, many: undefined, years: 20 };
    expect(sanitizePersisted({ withdraw: before }).withdraw.many).toEqual(DEFAULT_WITHDRAW.many);
    const odd = { method: 'guess', runs: 3, sustain: 20, seed: 9, sd: 22 };
    expect(sanitizePersisted({ withdraw: { many: odd } }).withdraw.many).toEqual({
      ...DEFAULT_WITHDRAW.many,
      seed: 9,
      sd: 22,
    });
    // TY6's methods and choices: kept when they are the form's own, else their defaults.
    const ty6 = {
      method: 'regimes',
      crisis: 'us-2007',
      crisisStart: 'soon',
      crisisMonths: 999,
      family: { distribution: 'cauchy', df: 4 },
      bull: { mean: 10, sd: 12, stay: 97 },
    };
    expect(sanitizePersisted({ withdraw: { many: ty6 } }).withdraw.many).toEqual({
      ...DEFAULT_WITHDRAW.many,
      method: 'regimes',
      crisis: 'us-2007',
      family: { ...DEFAULT_WORLDS.family, df: 4 },
      bull: { mean: 10, sd: 12, stay: 97 },
    });
    // Model risk's methods (TY11): each box read alone, one of another kind its default.
    const risk = { risk: { windows: false, iid: 'no', guess: false } };
    expect(sanitizePersisted({ withdraw: { many: risk } }).withdraw.many.risk).toEqual({
      ...DEFAULT_WITHDRAW.many.risk,
      windows: false,
    });
    const compare = sanitizePersisted({ compare: { simulation: { method: 'iid', crisis: 'x' } } });
    expect(compare.compare.simulation).toMatchObject({ method: 'iid', crisis: 'x' });
    const guess = sanitizePersisted({ compare: { simulation: { method: 'guess' } } });
    expect(guess.compare.simulation.method).toBe('bootstrap');
  });

  it('read the apartment part by part, and give one stored before it its defaults', () => {
    expect(DEFAULT_WITHDRAW.home).toMatchObject({ include: false, role: 'kept', use: 'live' });
    // Settings of the tab's first version: no apartment.
    const before = { ...DEFAULT_WITHDRAW, home: undefined, years: 20 };
    expect(sanitizePersisted({ withdraw: before }).withdraw).toEqual({
      ...DEFAULT_WITHDRAW,
      years: 20,
    });
    const odd = {
      include: true,
      role: 'rented',
      use: 'office',
      value: -5,
      loanYears: 0,
      rent: 900,
    };
    expect(sanitizePersisted({ withdraw: { home: odd } }).withdraw.home).toEqual({
      ...DEFAULT_WITHDRAW.home,
      include: true,
      rent: 900,
    });
  });
});

it('a request carries the issuer the user confirmed, for its own assets only', () => {
  const { form } = usePlannerStore.getState();
  const asset = { symbol: ' spy', weight: 1, currency: 'USD' as const, dividendYield: 0 };
  expect(toRequest({ ...form, assets: [asset] }).assets[0]).not.toHaveProperty('issuer');
  const teva = { kind: 'share', country: 'IL' } as const;
  useIssuerStore.setState({ issuers: { SPY: { kind: 'fund', country: 'US' }, TEVA: teva } });
  const request = toRequest({ ...form, assets: [asset] });
  expect(request.assets[0]?.issuer).toEqual({ kind: 'fund', country: 'US' });
  expect(JSON.stringify(request)).not.toContain('TEVA');
  useIssuerStore.setState({ issuers: {} });
});
