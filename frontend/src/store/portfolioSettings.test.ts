import { PORTFOLIO_DEFAULTS, sanitizePortfolio } from './portfolioSettings.ts';

test('a stored Portfolio section keeps its valid values and drops the rest', () => {
  expect(sanitizePortfolio(undefined)).toEqual(PORTFOLIO_DEFAULTS);
  const got = sanitizePortfolio({
    min_trade_ils: 2500,
    max_fee_pct: 0, // the least is excluded
    tax_base: 'nominal',
    var_level_pct: 99,
    warn_holding_pct: 120,
    warn_top5_pct: 'x',
  });
  expect(got).toEqual({
    ...PORTFOLIO_DEFAULTS,
    min_trade_ils: 2500,
    tax_base: 'nominal',
    var_level_pct: 99,
  });
  expect(sanitizePortfolio({ tax_base: 'other' }).tax_base).toBe('law');
});

test('a loss bought back: none picked follows the loss rules, and the days are whole', () => {
  expect(sanitizePortfolio({ bought_back: 'exclude', bought_back_days: 30 })).toEqual({
    ...PORTFOLIO_DEFAULTS,
    bought_back: 'exclude',
    bought_back_days: 30,
  });
  expect(sanitizePortfolio({ bought_back: 'other', bought_back_days: 2.5 })).toEqual(
    PORTFOLIO_DEFAULTS,
  );
});

test('the messages: an unknown rule is dropped, an empty list is every rule off (RM4)', () => {
  expect(sanitizePortfolio({ guard_rules: ['drift', 'other', 'holding'] }).guard_rules).toEqual([
    'holding',
    'drift',
  ]);
  expect(sanitizePortfolio({ guard_rules: [] }).guard_rules).toEqual([]);
  expect(
    sanitizePortfolio({
      guard_rules: 'all',
      guard_telegram: 'yes',
      guard_band_pct: 21,
      typed_days: 0,
      thesis_months: 1.5,
    }),
  ).toEqual(PORTFOLIO_DEFAULTS);
});

test('the half-year report: an unknown loss mode and a part of a day fall back (RM3)', () => {
  const mine = { advance_losses: 'lenient', advance_remind_days: 0 };
  expect(sanitizePortfolio(mine)).toEqual({ ...PORTFOLIO_DEFAULTS, ...mine });
  expect(sanitizePortfolio({ advance_losses: 'all', advance_remind_days: 1.5 })).toEqual(
    PORTFOLIO_DEFAULTS,
  );
});

test('Now, or wait: an empty income and rate stay empty, and 0 is not empty (TX3)', () => {
  const mine = { next_income_ils: 0, wait_rate_pct: 0, max_wait_days: 30, wait_inflation_pct: -1 };
  expect(sanitizePortfolio(mine)).toEqual({ ...PORTFOLIO_DEFAULTS, ...mine });
  const wrong = { next_income_ils: -1, wait_rate_pct: '4', max_wait_days: 366 };
  expect(sanitizePortfolio(wrong)).toEqual(PORTFOLIO_DEFAULTS);
  expect(PORTFOLIO_DEFAULTS).toMatchObject({ next_income_ils: null, wait_rate_pct: null });
});

test('what the bank counts a late sale by: not known, unless it is one of the two (TX1)', () => {
  expect(PORTFOLIO_DEFAULTS.bank_year).toBe('unknown');
  expect(sanitizePortfolio({ bank_year: 'settlement' }).bank_year).toBe('settlement');
  expect(sanitizePortfolio({ bank_year: 'both' }).bank_year).toBe('unknown');
});

test('Holdings keeps its known columns, in the table’s order, and a sort by one of them (QW4)', () => {
  const kept = (holdings: unknown) => sanitizePortfolio({ holdings }).holdings;
  expect(kept(undefined)).toEqual(PORTFOLIO_DEFAULTS.holdings);
  expect(kept({ columns: ['tax', 'gone', 'units'], sort: { column: 'day' } })).toEqual({
    columns: ['units', 'tax'],
    sort: { column: 'day', descending: false },
    view: 'table',
  });
  expect(kept({ columns: [], sort: { column: 'gone', descending: true }, view: 'map' })).toEqual({
    columns: [],
    sort: null,
    view: 'map',
  });
  expect(kept({ columns: [], view: 'pie' }).view).toBe('table');
});
