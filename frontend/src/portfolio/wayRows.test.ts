import { wayRows, type Way } from './wayRows.ts';

const WAY: Way = {
  start: 0,
  put_in: 1000,
  prices: 200,
  dollar: -50,
  dividends: 0.004,
  interest: 0,
  fees: -10,
  tax: 0,
  value: 1140.004,
  sale_tax: null,
  sale_fees: null,
};
const read = (way: Way) =>
  wayRows(way, '2026-01-01').map((r) => [r.label, r.amounts[0], r.total ?? false]);

describe('the way to the value (WV5)', () => {
  it('leaves out the steps that moved nothing', () => {
    expect(read(WAY)).toEqual([
      ['Put in', 1000, true],
      ['Prices', 200, false],
      ['The dollar', -50, false],
      ['Fees', -10, false],
      ['Value', 1140.004, true],
    ]);
  });

  it('starts a later period at the value before it, and what was put in is a step', () => {
    const later = { ...WAY, start: 800, put_in: -100, value: 840 };
    expect(read(later).slice(0, 2)).toEqual([
      ['Value before 01/01/2026', 800, true],
      ['Put in', -100, false],
    ]);
    expect(read({ ...later, put_in: 0 })[1]?.[0]).toBe('Prices');
  });

  it('has the exchange rate in the prices in dollars', () => {
    expect(read({ ...WAY, dollar: null }).map(([label]) => label)).toEqual([
      'Put in',
      'Prices and the exchange rate',
      'Fees',
      'Value',
    ]);
  });

  it('goes on past the value only for a sale that costs something', () => {
    expect(read({ ...WAY, value: 1140, sale_tax: -40, sale_fees: 0 }).slice(-3)).toEqual([
      ['Value', 1140, true],
      ['Tax if all were sold today', -40, false],
      ['Left after that sale', 1100, true],
    ]);
    expect(read({ ...WAY, sale_tax: 0, sale_fees: 0 }).at(-1)?.[0]).toBe('Value');
  });
});
