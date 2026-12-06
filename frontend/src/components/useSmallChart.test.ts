import { isSmallChart } from './useSmallChart.ts';

describe('isSmallChart', () => {
  it('is small under 600 px wide or 420 px high', () => {
    expect(isSmallChart(430, 363)).toBe(true); // a 2×2 grid at 1280 px
    expect(isSmallChart(599, 800)).toBe(true);
    expect(isSmallChart(1200, 419)).toBe(true);
    expect(isSmallChart(600, 420)).toBe(false);
  });

  it('follows Settings › Chart’s threshold, or never (DEF4)', () => {
    expect(isSmallChart(700, 500, { width: 800, height: 300 })).toBe(true);
    expect(isSmallChart(900, 350, { width: 800, height: 300 })).toBe(false);
    expect(isSmallChart(100, 100, null)).toBe(false);
  });
});
