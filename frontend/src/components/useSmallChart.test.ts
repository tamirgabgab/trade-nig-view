import { isSmallChart } from './useSmallChart.ts';

describe('isSmallChart', () => {
  it('is small under 600 px wide or 420 px high', () => {
    expect(isSmallChart(430, 363)).toBe(true); // a 2×2 grid at 1280 px
    expect(isSmallChart(599, 800)).toBe(true);
    expect(isSmallChart(1200, 419)).toBe(true);
    expect(isSmallChart(600, 420)).toBe(false);
  });
});
