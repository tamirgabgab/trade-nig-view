import { setAmountsHidden } from '../components/formatNumber.ts';
import { DEFAULT_HOME } from '../store/plannerHomeStore.ts';
import { DEFAULT_FORM, type OptionContents, type Slot } from '../store/plannerStore.ts';
import { differences, optionNames, toScenario, type ComparedOptions } from './compare.ts';
import { DEFAULT_OBJECTIVE } from './objective.ts';
import { LOSS_MODES } from '../store/taxSettings.ts';

const TAXES = {
  purchase: [{ up_to: null, rate_pct: 8 }],
  betterment: { rate_pct: 25, single_home: false, ceiling: 5_008_000, linear: true, brackets: [] },
};
const QQQ = {
  ...DEFAULT_FORM,
  assets: [{ symbol: 'QQQ', weight: 100, currency: 'USD' as const, dividendYield: 0 }],
};
const contents = (
  a: Partial<OptionContents>,
  b: Partial<OptionContents>,
): Record<Slot, OptionContents> => ({
  a: { home: true, deposits: false, ...a },
  b: { home: false, deposits: false, ...b },
  c: { home: true, deposits: true },
  d: { home: false, deposits: true },
});

function options(changes: Partial<ComparedOptions> = {}): ComparedOptions {
  return {
    market: { a: DEFAULT_FORM, b: QQQ, c: DEFAULT_FORM, d: DEFAULT_FORM },
    home: {
      a: DEFAULT_HOME,
      b: { ...DEFAULT_HOME, price: 3_000_000 },
      c: DEFAULT_HOME,
      d: DEFAULT_HOME,
    },
    taxes: { a: TAXES, b: TAXES, c: TAXES, d: TAXES },
    contents: contents({}, {}),
    count: 2,
    pair: ['a', 'b'],
    discount: 10,
    objective: DEFAULT_OBJECTIVE,
    ...changes,
  };
}

describe('toScenario', () => {
  it('sets option A’s apartment against the same money in option B’s mix', () => {
    const request = toScenario(options());
    expect(request.end).toBe(DEFAULT_HOME.end);
    expect(request.inflation).toMatchObject({ mode: 'assumed', mean_pct: 2.5 });
    expect(request.forced_discount_pct).toBe(10);
    expect(request.x.home).toMatchObject({
      start: DEFAULT_HOME.start,
      price: 2_000_000,
      purchase: { tax_brackets: TAXES.purchase },
    });
    // The apartment carries no end or inflation of its own: the scenario has one of each.
    expect(request.x.home).not.toHaveProperty('end');
    expect(request.x.home).not.toHaveProperty('inflation');
    // Each option's mix is its own Market tab, so a surplus is invested there; no deposits.
    expect(request.x.market).toEqual({
      assets: [
        {
          symbol: 'SPY',
          weight: 100,
          currency: 'USD',
          dividend_yield_pct: 0,
          withheld_abroad_pct: 0,
        },
      ],
      use_fx: true,
      // A fresh form follows Settings › Market data's dollar source (DEF5).
      fx_source: 'boi',
      fees: { deposit_pct: 0, buy_pct: 0, sell_pct: 0, management_pct: 0, monthly_fee: 0 },
      taxes: {
        gains_pct: 25,
        dividend_pct: 25,
        base: 'nominal',
        timing: 'end',
        rebalance: false,
        shield: false,
        losses: LOSS_MODES.law,
      },
      fill: { mode: 'close', granularity: 'medium', seed: null },
    });
    expect(request.y.home ?? null).toBeNull();
    expect(request.y.market).toMatchObject({ assets: [{ symbol: 'QQQ' }] });
    expect(request.y.market).not.toHaveProperty('deposits');
  });

  it('adds an option’s own deposits, and its apartment, only when it contains them', () => {
    const request = toScenario(
      options({ contents: contents({ deposits: true }, { home: true, deposits: true }) }),
    );
    expect(request.x.market).toMatchObject({
      deposits: [{ date: '2015-01-02', amount: 10_000 }],
      recurring: [{ start: '2015-02-01', amount: 1500, count: 119 }],
    });
    expect(request.y.home).toMatchObject({ price: 3_000_000 });
    expect(request.y.market).toMatchObject({ assets: [{ symbol: 'QQQ' }], deposits: [{}] });
  });

  it('sells each apartment on its own day and ends on the later sale, or on the market’s end', () => {
    const late = { ...DEFAULT_HOME, end: '2030-06-15' };
    const only = options({
      home: { a: DEFAULT_HOME, b: late, c: DEFAULT_HOME, d: DEFAULT_HOME },
      contents: contents({ home: false, deposits: true }, { home: true }),
    });
    expect(toScenario(only).end).toBe('2030-06-15');
    const both = toScenario(
      options({
        home: { a: late, b: DEFAULT_HOME, c: late, d: late },
        contents: contents({}, { home: true }),
      }),
    );
    expect(both.end).toBe('2030-06-15');
    expect(both.x.sold_on).toBe('2030-06-15');
    expect(both.y.sold_on).toBe(DEFAULT_HOME.end);
    const none = options({ contents: contents({ home: false, deposits: true }, {}) });
    expect(toScenario(none).end).toBe(DEFAULT_FORM.end);
  });
});

describe('toScenario with more options (TY7)', () => {
  it('sends options C and D only when they are compared, and the pair by its places', () => {
    const two = toScenario(options());
    expect([two.more, two.pair]).toEqual([[], [0, 1]]);
    const late = { ...DEFAULT_HOME, end: '2031-03-01' };
    const four = toScenario(
      options({
        count: 4,
        pair: ['b', 'd'],
        market: { a: DEFAULT_FORM, b: QQQ, c: QQQ, d: DEFAULT_FORM },
        home: { a: DEFAULT_HOME, b: DEFAULT_HOME, c: late, d: DEFAULT_HOME },
      }),
    );
    expect(four.pair).toEqual([1, 3]);
    expect(four.more).toHaveLength(2);
    // C holds an apartment sold last: the comparison ends on its sale.
    const [c, d] = four.more;
    expect(c).toMatchObject({ sold_on: '2031-03-01', market: { assets: [{ symbol: 'QQQ' }] } });
    expect(d?.home).toBeUndefined();
    expect(four.end).toBe('2031-03-01');
    // Options A and B are the same request as with two.
    expect([four.x, four.y]).toEqual([two.x, two.y]);
  });
});

describe('optionNames', () => {
  it('names each option for what it contains, with a letter only when both are alike', () => {
    expect(optionNames(contents({}, {}))).toEqual(['Apartment', 'Market']);
    expect(optionNames(contents({ deposits: true }, {}))).toEqual([
      'Apartment and account',
      'Market',
    ]);
    expect(optionNames(contents({}, { home: true }))).toEqual(['Apartment A', 'Apartment B']);
    expect(optionNames(contents({ home: false }, { deposits: true }))).toEqual([
      'Market A',
      'Market B',
    ]);
    expect(
      optionNames(contents({ home: false, deposits: true }, { home: true, deposits: true })),
    ).toEqual(['Market', 'Apartment and account']);
  });

  it('letters every alike name among three or four options (TY7)', () => {
    // C holds an apartment and deposits, D deposits alone.
    expect(optionNames(contents({}, {}), 4)).toEqual([
      'Apartment',
      'Market B',
      'Apartment and account',
      'Market D',
    ]);
    expect(optionNames(contents({}, {}), 3)).toEqual([
      'Apartment',
      'Market',
      'Apartment and account',
    ]);
  });
});

describe('differences', () => {
  afterEach(() => {
    setAmountsHidden(false);
  });

  it('writes the inputs that differ, those in money hidden with Hide amounts on (QW5)', () => {
    const { market, home } = options();
    const b = {
      ...DEFAULT_HOME,
      price: 3_000_000,
      costs: { ...DEFAULT_HOME.costs, lawyer: 9_000, broker: 1.5 },
    };
    const rows = () =>
      Object.fromEntries(
        differences({ ...market, b: market.a }, { ...home, b }, ['a', 'b']).map((d) => [
          d.input,
          d.b,
        ]),
      );
    expect(rows()).toEqual({
      'apartment › price': '3,000,000',
      'apartment › costs › lawyer': '9,000',
      'apartment › costs › broker': '1.50',
    });
    setAmountsHidden(true);
    expect(rows()).toEqual({
      'apartment › price': '••••',
      'apartment › costs › lawyer': '••••',
      'apartment › costs › broker': '1.50',
    });
  });
});
