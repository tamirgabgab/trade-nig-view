import { fireEvent, render, screen } from '@testing-library/react';

import { WatchlistHeatmap } from './WatchlistHeatmap.tsx';

describe('WatchlistHeatmap', () => {
  it('shows a tile per symbol with its change, coloured by the move; a click picks it', () => {
    const pick = vi.fn();
    render(
      <WatchlistHeatmap
        tiles={[
          { symbol: 'AAPL', display: 'AAPL', changePct: 0.77 },
          { symbol: 'MSFT', display: 'MSFT', changePct: -5.08 },
          { symbol: 'SPX', display: 'SPX', changePct: null },
        ]}
        active="AAPL"
        strength="normal"
        onPick={pick}
      />,
    );
    const aapl = screen.getByRole('button', { name: /AAPL/ });
    expect(aapl).toHaveTextContent('+0.77%');
    expect(aapl).toHaveAttribute('aria-current', 'true');
    expect(screen.getByRole('button', { name: /MSFT/ }).getAttribute('style')).toContain(
      'var(--color-loss-fill) 40%',
    );
    expect(screen.getByRole('button', { name: /SPX/ })).toHaveTextContent('—');
    fireEvent.click(screen.getByRole('button', { name: /MSFT/ }));
    expect(pick).toHaveBeenCalledWith('MSFT');
  });

  it.each([
    ['subtle', 25],
    ['strong', 60],
  ] as const)('tints a full move %s at %d%% (DEF3)', (strength, share) => {
    render(
      <WatchlistHeatmap
        tiles={[{ symbol: 'MSFT', display: 'MSFT', changePct: -5.08 }]}
        active="AAPL"
        strength={strength}
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByRole('button', { name: /MSFT/ }).getAttribute('style')).toContain(
      `var(--color-loss-fill) ${String(share)}%`,
    );
  });

  it('renders nothing for an empty list', () => {
    const { container } = render(
      <WatchlistHeatmap tiles={[]} active="AAPL" strength="normal" onPick={vi.fn()} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
