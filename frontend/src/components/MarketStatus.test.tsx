import { render, screen } from '@testing-library/react';

import type { SymbolInfo } from '../api/market.ts';
import { MarketStatus } from './MarketStatus.tsx';

// Only the fields the market clock reads.
const info = { timezone: 'America/New_York', sessionStart: null } as unknown as SymbolInfo;

describe('MarketStatus', () => {
  it('names the market state to a screen reader, with the label or as the dot alone (V6-12)', () => {
    const { unmount } = render(<MarketStatus info={info} />);
    expect(screen.getByText(/^Market (open|closed)$/)).not.toHaveAttribute('aria-label');
    unmount();
    render(<MarketStatus info={info} compact />);
    expect(screen.getByRole('img', { name: /^Market (open|closed)$/ })).toBeInTheDocument();
  });
});
