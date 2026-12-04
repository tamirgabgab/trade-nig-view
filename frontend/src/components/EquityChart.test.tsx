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
});
