import { render, screen } from '@testing-library/react';

import { CompareLegend } from './CompareLegend.tsx';

describe('CompareLegend', () => {
  it('says why a synthetic symbol has no line on a minute chart', () => {
    render(
      <CompareLegend
        compare={[
          {
            symbol: 'SYN:WALK',
            display: 'SYN:WALK',
            bars: [],
            decimals: 2,
            synthetic: true,
            note: 'no minute bars',
          },
        ]}
        time={undefined}
      />,
    );
    const row = screen.getByRole('listitem');
    expect(row).toHaveTextContent('SYN:WALKSYNno minute bars');
    expect(screen.getByRole('img', { name: 'Synthetic' })).toBeInTheDocument();
  });

  it('shows the field the lines draw at the bar', () => {
    const bar = { time: '2026-01-02', open: 1, high: 4, low: 0.5, close: 2, volume: 0 };
    const compare = [
      { symbol: 'MSFT', display: 'MSFT', bars: [bar], decimals: 2, synthetic: false, note: null },
    ];
    const { rerender } = render(<CompareLegend compare={compare} time="2026-01-02" />);
    expect(screen.getByRole('listitem')).toHaveTextContent('2.00');
    rerender(<CompareLegend compare={compare} time="2026-01-02" field="high" />);
    expect(screen.getByRole('listitem')).toHaveTextContent('4.00');
  });
});
