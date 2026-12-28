import { useIssuerStore } from './issuerStore.ts';
import { DEFAULT_FORM } from './plannerStore.ts';
import { useSettingsStore } from './settingsStore.ts';
import {
  DEFAULT_HINDSIGHT,
  fromMarket,
  missing,
  notCopied,
  NEW_EVERY,
  readAmounts,
  readDeposits,
  readHindsight,
  toHindsight,
  useHindsightStore,
  withColours,
  type HindsightForm,
  type HindsightStock,
} from './hindsightStore.ts';

const stock = { symbol: 'AAPL', currency: 'USD' as const, dividendYield: 0, withheld: 0 };
const form = (changes: Partial<HindsightForm>): HindsightForm => ({
  ...DEFAULT_HINDSIGHT,
  stocks: [stock],
  ...changes,
});

describe('toHindsight', () => {
  it('sends what the form opens with: once a year in January, 0.08% and 0.06%, cash at 0%', () => {
    const sent = toHindsight(form({}));
    expect(sent.assets).toEqual([
      {
        symbol: 'AAPL',
        weight: 1,
        currency: 'USD',
        dividend_yield_pct: 0,
        withheld_abroad_pct: 0,
      },
    ]);
    expect(sent.deposits).toEqual([{ date: '2015-01-02', amount: 10_000 }]);
    expect(sent.end).toBeNull();
    expect(sent.buy).toEqual({ every_months: 12, month: 1, deposits: false });
    expect(sent.switch).toEqual(sent.buy);
    expect(sent.costs).toMatchObject({ buy_pct: 0.08, sell_pct: 0.06, least_commission: 0 });
    expect(sent.cash).toMatchObject({ source: 'rate', rate_pct: 0 });
    // Settings' rates and loss rules, as they are now: a change there is another request.
    const { planner } = useSettingsStore.getState();
    expect(sent.taxes).toEqual({
      gains_pct: planner.gains_tax_pct,
      dividend_pct: planner.dividend_tax_pct,
      base: 'nominal',
      losses: planner.losses,
      surtax: false,
      other_income: 0,
    });
    useSettingsStore.setState({ planner: { ...planner, gains_tax_pct: 30 } });
    expect(toHindsight(form({})).taxes.gains_pct).toBe(30);
    useSettingsStore.setState({ planner });
  });

  it('sends what the user confirmed a stock is to the tax, as Market does', () => {
    const issuer = { kind: 'fund' as const, country: 'IL' as const };
    useIssuerStore.setState({ issuers: { AAPL: issuer } });
    expect(toHindsight(form({})).assets[0]).toMatchObject({ issuer });
    useIssuerStore.setState({ issuers: {} });
  });

  it('sends each rhythm, and a typed rate only when cash earns one', () => {
    const sent = toHindsight(
      form({
        buy: { often: 'deposits', months: 9 },
        switch: { often: '0', months: 9 },
        month: 0,
        cash: { ...DEFAULT_HINDSIGHT.cash, kind: 'rate', rate: 2 },
      }),
    );
    expect(sent.buy).toEqual({ every_months: 0, month: null, deposits: true });
    expect(sent.switch).toEqual({ every_months: 0, month: null, deposits: false });
    expect(sent.cash.rate_pct).toBe(2);
    expect(toHindsight(form({ buy: { often: 'n', months: 18 } })).buy.every_months).toBe(18);
    const boi = toHindsight(form({ cash: { ...DEFAULT_HINDSIGHT.cash, kind: 'boi', spread: 1 } }));
    expect(boi.cash).toMatchObject({ source: 'boi', rate_pct: 0, spread_pct: 1 });
  });

  it('sends a changing amount as it is chosen, and nothing of the choice left', () => {
    const row = { ...NEW_EVERY, start: '2020-01-01', raisePct: 5, amounts: '1000, 1500, 800' };
    const [same, raised, listed, ended, empty] =
      toHindsight(
        form({
          every: [
            row,
            { ...row, change: 'raise', indexed: true },
            { ...row, change: 'list', times: 7 },
            { ...row, change: 'list', listEnds: true },
            { ...row, start: '' },
          ],
        }),
      ).recurring ?? [];
    expect(same).toMatchObject({ raise_pct: 0, indexed: false, amounts: [], count: 0 });
    expect(raised).toMatchObject({ raise_pct: 5, indexed: true, amounts: [] });
    expect(listed).toMatchObject({ raise_pct: 0, amounts: [1000, 1500, 800], count: 7 });
    expect(ended).toMatchObject({ count: 3 });
    expect(empty).toBeUndefined();
  });
});

describe('typed lists', () => {
  it('reads amounts with a comma, a space or a thousands separator', () => {
    expect(readAmounts('1000, 1500, 800')).toEqual([1000, 1500, 800]);
    expect(readAmounts('1000,1500,800')).toEqual([1000, 1500, 800]);
    expect(readAmounts('₪1,000; 1,500.50 0')).toEqual([1000, 1500.5, 0]);
    expect(readAmounts('10,20')).toEqual([10, 20]);
    expect(readAmounts('1000')).toEqual([1000]);
    // Three amounts, or one of half a billion: refused, not guessed.
    expect(readAmounts('500,800,900')).toBeNull();
    for (const bad of ['1000, x', '  ', '1e9', '-5', '1000, -5'])
      expect(readAmounts(bad)).toBeNull();
  });

  it('reads a spreadsheet’s two columns, or names the line it cannot', () => {
    expect(readDeposits('2020-01-15\t10,000\n\n01/03/2021, ₪5000.5\n15 Mar 2022  300')).toEqual([
      { date: '2020-01-15', amount: 10_000 },
      { date: '2021-03-01', amount: 5000.5 },
      { date: '2022-03-15', amount: 300 },
    ]);
    expect(readDeposits('2020-01-15 100\n31/02/2021 100')).toBe(
      'Line 2 is not a date and an amount: 31/02/2021 100',
    );
    expect(readDeposits('2020-01-15 -5')).toMatch(/^Line 1/);
    expect(readDeposits('2020-01-15')).toMatch(/^Line 1/);
    // A third column (a balance) is not more digits of the amount.
    expect(readDeposits('2020-01-15\t1000\t5000')).toMatch(/^Line 1/);
  });
});

describe('fromMarket', () => {
  it('takes the Market plan, and keeps the commissions here where Market has none', () => {
    const market = {
      ...DEFAULT_FORM,
      assets: [
        { symbol: ' spy ', weight: 60, currency: 'USD' as const, dividendYield: 1.5, withheld: 25 },
        { symbol: 'SPY', weight: 40, currency: 'USD' as const, dividendYield: 0 },
        { symbol: '', weight: 10, currency: 'USD' as const, dividendYield: 0 },
      ],
      recurring: [{ start: '2015-02-01', amount: 1500, everyMonths: 3, count: 40, indexed: true }],
      fees: { deposit: 0, buy: 0, sell: 0.2, management: 0.6, monthly: 5 },
    };
    const got = { ...DEFAULT_HINDSIGHT, ...fromMarket(market, DEFAULT_HINDSIGHT) };
    expect(got.stocks).toEqual([
      { symbol: 'SPY', currency: 'USD', dividendYield: 1.5, withheld: 25 },
    ]);
    expect(got.costs).toMatchObject({ buy: 0.08, sell: 0.2, management: 0.6, monthly: 5 });
    expect(got.end).toBe(DEFAULT_FORM.end);
    const [row] = toHindsight(got).recurring ?? [];
    expect(row).toMatchObject({ every: 3, unit: 'months', count: 40, indexed: true, raise_pct: 0 });
  });
});

describe('notCopied', () => {
  it('names what this form cannot hold', () => {
    expect(notCopied(DEFAULT_FORM)).toEqual([]);
    const rule = { ...DEFAULT_FORM.rule, kind: 'dip' as const };
    expect(notCopied({ ...DEFAULT_FORM, equity: true, rule })).toEqual([
      'the Equity tab’s sales',
      'the deposit rule',
    ]);
  });
});

describe('the limits (MX4)', () => {
  const two = [stock, { ...stock, symbol: 'MSFT' }];
  const limited = (changes: Partial<HindsightForm['limits']>, stocks: HindsightStock[] = two) =>
    form({ stocks, limits: { ...DEFAULT_HINDSIGHT.limits, ...changes } });

  it('sends none until one is on, whatever its fields hold', () => {
    const [first = stock, second = stock] = two;
    const typed = [{ ...first, least: 10, share: 70 }, second];
    expect(toHindsight(limited({ keep: 'always' }, typed)).limits).toEqual({
      split: 'one',
      least_pct: 0,
      most_pct: 100,
      shares: [],
      keep: 'money',
      band_pct: 5,
      switches: null,
      stocks: 0,
      standing: false,
      apart_months: 0,
      invested: false,
    });
    expect(toHindsight(limited({ capped: true, switches: 0 })).limits.switches).toBe(0);
  });

  it('holds the run while the shares cannot be', () => {
    const [first = stock, second = stock] = two;
    expect(missing(limited({ split: 'range' }))).toBeNull();
    expect(missing(limited({ split: 'range', leastShare: 60, mostShare: 70 }))).toMatch(/together/);
    expect(missing(limited({ split: 'best', leastShare: 50 }))).toBe(
      'The least weight of AAPL is above its most.',
    );
    const own = [
      { ...first, share: 33.4 },
      { ...second, share: 66.6 },
    ];
    expect(missing(limited({ split: 'fixed' }, own))).toBeNull();
    expect(missing(limited({ split: 'fixed' }))).toBe('Give a stock a weight.');
  });

  it('comes back from the browser, and what cannot be is dropped', () => {
    const [first = stock, second = stock] = two;
    const kept = limited({ split: 'fixed', keep: 'band', bestDays: false, capped: false }, [
      { ...first, share: 40 },
      { ...second, least: 5, most: 50 },
    ]);
    expect(readHindsight(JSON.parse(JSON.stringify(kept)))).toEqual(kept);
    const read = readHindsight({
      ...kept,
      stocks: [{ ...first, share: 400, least: 'x' }],
      limits: { least: 6, split: 'all', keep: 'never', switches: '3' },
    });
    expect(read.stocks).toEqual([first]);
    expect(read.limits).toEqual({ ...DEFAULT_HINDSIGHT.limits, least: 6 });
  });
});

describe('missing', () => {
  it('says what a form lacks: a stock, a day, or the amounts of a list', () => {
    expect(missing(DEFAULT_HINDSIGHT)).toBe('Add a stock to run.');
    expect(missing(form({}))).toBeNull();
    expect(missing(form({ deposits: [{ date: '', amount: 5 }] }))).toBe(
      'Enter the day of a deposit.',
    );
    const row = { ...NEW_EVERY, start: '2020-01-01' };
    const list = { ...row, change: 'list' as const };
    expect(missing(form({ every: [row, list] }))).toBe('Type the amounts of repeated deposit 2.');
    expect(missing(form({ every: [{ ...list, amounts: '5, 6' }] }))).toBeNull();
  });
});

describe('readHindsight', () => {
  it('gives back a form that was stored', () => {
    const kept = form({
      every: [
        { ...NEW_EVERY, start: '2020-01-01', unit: 'weeks', change: 'list', amounts: '5, 6' },
      ],
      taxes: { gains: 30, dividend: null, base: 'law', surtax: true, income: 300_000 },
      fund: { ceiling: 10_000, management: null },
      cash: { ...DEFAULT_HINDSIGHT.cash, kind: 'boi' },
    });
    expect(readHindsight(JSON.parse(JSON.stringify(kept)))).toEqual(kept);
  });

  it('puts what cannot be shown back to its default', () => {
    expect(readHindsight(null)).toEqual(DEFAULT_HINDSIGHT);
    const read = readHindsight({
      stocks: [{ symbol: 'A', currency: 'GBP' }, 'x', {}],
      deposits: [{ date: '1/1/20', amount: 'a' }],
      every: [{ unit: 'hours', change: 'odd', start: 5 }],
      buy: { often: '7' },
      month: 13,
      end: 'soon',
      cash: { kind: 'gold' },
      taxes: { gains: 'x', base: 'none' },
    });
    expect(read.stocks).toEqual([{ symbol: 'A', currency: 'USD', dividendYield: 0, withheld: 0 }]);
    expect(read.deposits).toEqual([{ date: '', amount: 1 }]);
    expect(read.every).toEqual([NEW_EVERY]);
    expect(read).toMatchObject({ buy: { often: '12' }, month: 1, end: '', cash: { kind: 'none' } });
    expect(read.taxes).toEqual(DEFAULT_HINDSIGHT.taxes);
  });
});

describe('the names’ colours (MX3b)', () => {
  const NAMES = Array.from({ length: 14 }, (_, i) => `S${String(i + 1)}`);

  it('gives twelve names a colour each, the most held first, and the rest none', () => {
    const got = withColours({}, NAMES);
    expect(NAMES.slice(0, 12).map((n) => got[n])).toEqual(
      Array.from({ length: 12 }, (_, i) => String(i + 1)),
    );
    expect(Object.keys(got)).toEqual(NAMES.slice(0, 12));
  });

  it('keeps a name’s colour in the next plan, and gives a new one another', () => {
    const first = withColours({}, ['AAPL', 'MSFT']);
    const next = withColours(first, ['NVDA', 'MSFT']);
    expect(next).toEqual({ AAPL: '1', MSFT: '2', NVDA: '3' });
    // Two names that met the same colour in two plans: the one held more keeps it.
    expect(withColours({ A: '1', B: '1' }, ['B', 'A'])).toEqual({ B: '1', A: '2' });
    // No colour is free of every name ever seen: one that no name of this plan has.
    const full = withColours({}, NAMES.slice(0, 12));
    const got = withColours(full, ['NEW', 'S1']);
    expect([got['NEW'], got['S1']]).toEqual(['2', '1']);
  });

  it('leaves the user’s own colour, which takes none of the twelve', () => {
    const got = withColours({ S1: '#ff0000' }, NAMES);
    expect(got['S1']).toBe('#ff0000');
    expect(got['S13']).toBe('12');
    expect(got['S14']).toBeUndefined();
    useHindsightStore.setState({ colours: got });
    useHindsightStore.getState().unpaint(NAMES);
    expect(new Set(NAMES.map((n) => useHindsightStore.getState().colours[n])).size).toBe(13);
    expect(useHindsightStore.getState().colours['S1']).toMatch(/^\d+$/);
  });

  it('reads back only what can be drawn', async () => {
    useHindsightStore.setState({ colours: { A: '3', B: '#00ff00' } });
    const saved = localStorage.getItem('chartlab.hindsight') ?? '';
    localStorage.setItem(
      'chartlab.hindsight',
      saved.replace('"A":"3"', '"A":"3","C":"13","D":7,"E":"url(x)"'),
    );
    await useHindsightStore.persist.rehydrate();
    expect(useHindsightStore.getState().colours).toEqual({ A: '3', B: '#00ff00' });
  });
});
