import { render, screen } from '@testing-library/react';

import { EquityChart } from './EquityChart.tsx';

const BASE = {
  time: [1_762_300_800, 1_762_387_200, 1_762_473_600],
  equity: [100, 102, 98],
  held: [100, 101, 103],
  split: null,
  capital: 100,
  height: 160,
  zone: 'UTC',
};

describe('EquityChart (AG5 band)', () => {
  it('draws the band beneath the curves and reads it at the last point', () => {
    const { container } = render(
      <EquityChart
        {...BASE}
        band={{
          p5: [99, 99, 100],
          p50: [100, 101, 102],
          p95: [101, 103, 105],
          lower: [97, 97, 98],
        }}
      />,
    );
    expect(container.querySelectorAll('g[aria-hidden="true"] path')).toHaveLength(3);
    expect(screen.getByText('Band')).toBeInTheDocument();
  });

  it('draws no band whose points are not the curve’s', () => {
    const { container } = render(
      <EquityChart {...BASE} band={{ p5: [1], p50: [1], p95: [1], lower: [1] }} />,
    );
    expect(container.querySelectorAll('g[aria-hidden="true"] path')).toHaveLength(0);
    expect(screen.queryByText('Band')).toBeNull();
  });

  it('dates the bottom with evenly spread days, and scales the drawdown from 0 to its deepest (UX10)', () => {
    const time = Array.from({ length: 30 }, (_, i) => 1_762_300_800 + i * 86_400);
    const equity = time.map((_, i) => 100 - (i % 7));
    const { container } = render(
      <EquityChart {...BASE} time={time} equity={equity} held={equity} band={null} />,
    );
    const texts = [...container.querySelectorAll('text')].map((t) => t.textContent);
    const dates = texts.filter((t) => /^\d{2}\/\d{2}\/\d{4}$/.test(t));
    expect(dates.length).toBeGreaterThanOrEqual(2);
    expect(dates.length).toBeLessThanOrEqual(6);
    expect(dates[0]).toBe('05/11/2025');
    expect(dates.at(-1)).toBe('04/12/2025');
    // The drawdown's ticks are round numbers from 0 down (BT5).
    expect(texts.filter((t) => t.endsWith('%'))).toEqual(['−5.00%', '0.00%']);
  });

  it('names each day once on an intraday curve', () => {
    const time = Array.from({ length: 40 }, (_, i) => 1_762_335_000 + i * 1_800);
    const equity = time.map((_, i) => 100 + (i % 5));
    const { container } = render(
      <EquityChart {...BASE} time={time} equity={equity} held={equity} band={null} />,
    );
    const dates = [...container.querySelectorAll('text')]
      .map((t) => t.textContent)
      .filter((t) => /^\d{2}\/\d{2}\/\d{4}$/.test(t));
    expect(dates).toEqual([...new Set(dates)]);
    expect(dates.length).toBeGreaterThan(0);
  });

  it('says why its scale is what it is, of what it draws (QW4)', () => {
    render(<EquityChart {...BASE} subject="portfolio" />);
    // Auto's rule is the field's tooltip, read out with it (BT5).
    expect(screen.getByRole('combobox', { name: 'Scale' })).toHaveAccessibleDescription(
      /the portfolio fills ¼ or more of the axis/,
    );
  });
});
