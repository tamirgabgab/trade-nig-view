import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { IndexTile } from '../api/markets.ts';
import { IndexTiles } from './IndexTiles.tsx';

const tile = (over: Partial<IndexTile>): IndexTile => ({
  symbol: 'BTC-USD',
  display: 'BTC',
  name: 'Bitcoin',
  time: '2026-11-21',
  session: '2026-11-21',
  last: 90_000,
  previous: 88_000,
  change: 90_000 / 88_000 - 1,
  live: false,
  spark: [],
  proxy: null,
  ...over,
});

describe('the index tiles', () => {
  it("prices a coin's tile live on its UTC day, and charts it", () => {
    const onChart = vi.fn();
    render(
      <IndexTiles
        tiles={[tile({ session: '2026-11-22', last: 91_000, live: true })]}
        onChart={onChart}
      />,
    );
    const button = screen.getByRole('button', { name: /^BTC 22\/11\/2026 91,000\.00 / });
    expect(button).toHaveAccessibleName(/ live: Bitcoin\. Chart it$/);
    expect(button).toHaveTextContent(/live$/);
    button.click();
    expect(onChart).toHaveBeenCalledWith('BTC-USD');
  });

  it('shows an index by its last close, not live', () => {
    render(<IndexTiles tiles={[tile({ symbol: '^GSPC', display: 'SPX' })]} onChart={vi.fn()} />);
    expect(screen.getByRole('button', { name: /^SPX 21\/11\/2026 / })).not.toHaveAccessibleName(
      / live:/,
    );
  });
});
