import { offsetValues } from './useChartIndicators.ts';

describe('offsetValues', () => {
  const values = [1, 2, 3, 4];

  it('leaves the values as they are without an offset', () => {
    const drawn = offsetValues(values, 0);
    expect(drawn.values).toBe(values);
    expect(drawn.ahead).toEqual([]);
  });

  it('moves the values right, the last ones past the last bar', () => {
    expect(offsetValues(values, 2)).toEqual({ values: [null, null, 1, 2], ahead: [3, 4] });
  });

  it('moves the values left, the last bars left empty', () => {
    expect(offsetValues(values, -1)).toEqual({ values: [2, 3, 4, null], ahead: [] });
  });

  it('caps an offset longer than the bars', () => {
    expect(offsetValues([1, 2], 5)).toEqual({ values: [null, null], ahead: [1, 2] });
    expect(offsetValues([1, 2], -5)).toEqual({ values: [null, null], ahead: [] });
  });
});
