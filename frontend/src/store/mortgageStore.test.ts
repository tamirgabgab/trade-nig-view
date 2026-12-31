import type { LedgerLoan } from '../api/ledger.ts';
import {
  exampleMortgage,
  fromApartment,
  fromLoan,
  lacks,
  readMortgage,
  toMortgage,
  toRefinance,
  useMortgageStore,
} from './mortgageStore.ts';
import { DEFAULT_HOME } from './plannerHomeStore.ts';
import { useSettingsStore } from './settingsStore.ts';

const LOAN: LedgerLoan = {
  id: 1,
  name: 'Bank loan',
  day: '2024-01-10',
  amount: 500_000,
  months: 240,
  rate_kind: 'variable',
  rate_pct: 3.1,
  linked: true,
  reset_years: 2,
  repayment: 'equal_principal',
  balances: [],
  now: 450_000.456,
  payment: 3000,
  rate_now_pct: 3.1,
  ends: '2044-01-10',
};

describe('the Mortgage tab’s form', () => {
  it('sends the example loan, what is not typed as null and Settings’ tax', () => {
    const { planner, set } = useSettingsStore.getState();
    set({ planner: { ...planner, gains_tax_pct: 28 } });
    const request = toMortgage(exampleMortgage());
    set({ planner });
    expect(request.tracks.map((t) => [t.kind, t.linked, t.amount, t.months])).toEqual([
      ['fixed', false, 333_000, 288],
      ['prime', false, 333_000, 288],
      ['variable', true, 334_000, 288],
    ]);
    expect(request).toMatchObject({
      amounts: 'left',
      amount: 100_000,
      day: null,
      average_pct: null,
      granted_pct: null,
      rate_pct: null,
      tax_pct: 28,
      inflation_pct: 2,
      return_pct: 6,
    });
    expect('account_id' in request).toBe(false);
  });

  it('sends what is typed, all of a track as null, and a holding with its price', () => {
    const form = {
      ...exampleMortgage(),
      whole: true,
      ownAverage: true,
      average: 3,
      granted: 5,
      ownRate: true,
      rate: 2,
      tax: 20,
      money: 'holding' as const,
      holding: { account: 7, symbol: 'AAPL' },
      price: 150,
    };
    expect(toMortgage(form)).toMatchObject({
      amount: null,
      average_pct: 3,
      granted_pct: null, // the Bank of Israel's: each is typed apart
      rate_pct: 2,
      tax_pct: 20,
      account_id: 7,
      symbol: 'AAPL',
      price: null, // the last close
    });
    expect(toMortgage({ ...form, ownPrice: true })).toMatchObject({ price: 150 });
    expect(toMortgage({ ...form, ownGranted: true })).toMatchObject({ granted_pct: 5 });
    expect(lacks(form)).toBeNull();
    expect(lacks({ ...form, holding: null })).toBe('Pick the holding to sell from.');
    expect(lacks({ ...form, start: '' })).toMatch(/taken/);
    expect(lacks({ ...form, tracks: [] })).toBe('Add a track.');
  });

  it('takes the apartment’s mortgage as it was borrowed', () => {
    const loan = fromApartment(DEFAULT_HOME);
    expect(loan).toMatchObject({ start: '2015-01-15', amounts: 'borrowed', whole: true, track: 0 });
    expect(loan?.tracks?.map((t) => [t.type, t.amount, t.months])).toEqual([
      ['fixed', 476_000, 300],
      ['prime', 462_000, 300],
      ['variable_linked', 462_000, 300],
    ]);
    expect(fromApartment({ ...DEFAULT_HOME, equity: DEFAULT_HOME.price })).toBeNull();
    expect(fromApartment({ ...DEFAULT_HOME, tracks: [] })).toBeNull();
    // A track that has ended is not of the loan any more.
    const [first, ...rest] = DEFAULT_HOME.tracks.map((t, i) => ({ ...t, years: i === 0 ? 5 : 25 }));
    if (first === undefined) throw new Error('three tracks');
    expect(fromApartment({ ...DEFAULT_HOME, tracks: [first, ...rest] })?.tracks).toEqual(
      loan?.tracks?.slice(1),
    );
    expect(fromApartment({ ...DEFAULT_HOME, tracks: [first] })).toBeNull();
  });

  it('takes a loan of Net worth by what is left of it', () => {
    expect(fromLoan(LOAN)).toMatchObject({
      start: '2024-01-10',
      amounts: 'left',
      tracks: [
        {
          type: 'variable_linked',
          rate: 3.1,
          resetYears: 2,
          repayment: 'equal_principal',
          amount: 450_000.46,
          months: 240,
        },
      ],
    });
    expect(fromLoan({ ...LOAN, now: 0 })).toBeNull();
    expect(fromLoan({ ...LOAN, now: null })).toBeNull();
    expect(fromLoan({ ...LOAN, rate_kind: 'prime' })).toBeNull(); // prime and linked
    expect(fromLoan({ ...LOAN, rate_kind: 'prime', linked: false })?.tracks?.[0]?.type).toBe(
      'prime',
    );
  });

  it('reads back what it stored, and puts what it cannot send to the example’s', () => {
    const form = {
      ...exampleMortgage(),
      track: 2,
      tax: 20,
      day: '2027-01-01',
      holding: { account: 7, symbol: 'AAPL' },
    };
    expect(readMortgage(JSON.parse(JSON.stringify(form)))).toEqual(form);
    expect(readMortgage(null)).toEqual(exampleMortgage());
    const bad = readMortgage({
      start: 'x',
      tracks: [{ amount: 5, type: 'odd', repayment: 'odd' }],
      track: 2,
      money: 'stolen',
      holding: { account: '7' },
      tax: 'x',
    });
    expect(bad).toMatchObject({ track: 0, money: 'new', holding: null, tax: null });
    expect(bad.start).toBe(exampleMortgage().start);
    expect(bad.tracks).toMatchObject([{ amount: 5, type: 'fixed', repayment: 'spitzer' }]);
  });
});

describe('the Mortgage tab’s refinancing', () => {
  it('sends an offer of the same kind for every track, at the average rate and as long as is left', () => {
    const form = exampleMortgage();
    const request = toRefinance({ ...form, costs: 4000, feeInLoan: true });
    const same = { rate_pct: null, months: null, average_pct: null, granted_pct: null };
    expect(request.new).toEqual([
      { ...same, kind: 'fixed', linked: false, reset_years: 5, repayment: 'spitzer' },
      { ...same, kind: 'prime', linked: false, reset_years: 5, repayment: 'spitzer' },
      { ...same, kind: 'variable', linked: true, reset_years: 5, repayment: 'spitzer' },
    ]);
    expect(request).toMatchObject({ costs: 4000, fee_in_loan: true, day: null, notice: true });
    expect(request.tracks).toEqual(toMortgage(form).tracks);
    expect('return_pct' in request).toBe(false);
  });

  it('sends what is typed, a track that stays as null, and averages only where a fee is by them', () => {
    const [fixed, prime, linked] = exampleMortgage().tracks;
    if (!fixed || !prime || !linked) throw new Error('three tracks');
    const typed = { ownAverage: true, average: 4, ownGranted: true, granted: 5 };
    const tracks = [
      {
        ...fixed,
        repayment: 'equal_principal' as const,
        to: {
          ...fixed.to,
          ...typed,
          type: 'variable' as const,
          resetYears: 3,
          ownRate: true,
          rate: 3.9,
          ownMonths: true,
          months: 180,
        },
      },
      { ...prime, to: { ...prime.to, ...typed } },
      { ...linked, resetYears: 1, repayment: 'balloon' as const, to: { ...linked.to, ...typed } },
      { ...fixed, to: { ...fixed.to, on: false } },
    ];
    const [a, b, c, d] = toRefinance({ ...exampleMortgage(), tracks }).new;
    expect(a).toEqual({
      kind: 'variable',
      linked: false,
      reset_years: 3,
      repayment: 'equal_principal',
      months: 180,
      rate_pct: 3.9,
      average_pct: 4,
      granted_pct: 5,
    });
    expect(b).toMatchObject({ kind: 'prime', average_pct: null, granted_pct: null });
    expect(c).toMatchObject({ reset_years: 1, average_pct: null, repayment: 'spitzer' });
    expect(d).toBeNull();
  });

  it('needs a marked track, and not the holding of the other mode', () => {
    const form = exampleMortgage();
    expect(lacks({ ...form, money: 'holding' }, 'refinance')).toBeNull();
    const tracks = form.tracks.map((t) => ({ ...t, to: { ...t.to, on: false } }));
    expect(lacks({ ...form, tracks }, 'refinance')).toBe('Mark a track to refinance.');
    expect(lacks({ ...form, tracks })).toBeNull();
  });

  it('reads a form saved before it, and puts an unknown kind back', () => {
    const { tracks, ...form } = exampleMortgage();
    const before = tracks.map((t) => ({ ...t, to: undefined }));
    // Each by its own kind: a rate of 4.6 is no spread on prime.
    expect(readMortgage({ ...form, tracks: before }).tracks.map((t) => t.to)).toEqual(
      tracks.map((t) => t.to),
    );
    const odd = tracks.map((t) => ({ ...t, to: { ...t.to, type: 'x', months: 100 } }));
    expect(readMortgage({ ...form, tracks: odd }).tracks[0]?.to).toMatchObject({
      type: 'same',
      months: 100,
    });
  });

  it('keeps the mode when the inputs are reset', () => {
    const { setMode, reset } = useMortgageStore.getState();
    setMode('refinance');
    reset();
    expect(useMortgageStore.getState().mode).toBe('refinance');
    setMode('repay');
  });
});
