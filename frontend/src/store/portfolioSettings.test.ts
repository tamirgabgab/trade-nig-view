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
