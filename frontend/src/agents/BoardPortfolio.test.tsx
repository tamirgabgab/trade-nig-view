import { fireEvent, render, screen } from '@testing-library/react';

import type { Board } from '../api/agents.ts';
import { BoardPortfolio } from './BoardPortfolio.tsx';

const LIMITS = { max_exposure_pct: 100, max_symbol_pct: 25, max_positions: 12 };

const board = {
  capital: 100_000,
  portfolios: [
    {
      weighting: 'equal',
      target_volatility_pct: 10,
      limits: LIMITS,
      allocations: [{ symbol: 'AAPL', asked_pct: 20, amount: 20_000, units: 100, cut: [] }],
      cash: 80_000,
    },
    {
      weighting: 'risk_parity',
      target_volatility_pct: 10,
      limits: LIMITS,
      allocations: [
        { symbol: 'AAPL', asked_pct: 40, amount: 25_000, units: 125, cut: ['max_symbol'] },
        {
          symbol: 'MSFT',
          asked_pct: 40,
          amount: 20_000,
          units: 50,
          cut: ['max_symbol', 'max_exposure'],
        },
      ],
      cash: 75_000,
    },
  ],
} as unknown as Board; // only the fields the portfolio reads

describe('BoardPortfolio (AG4)', () => {
  it('shows the capital over the tickets, equally or by risk parity, with every limit that cut', () => {
    render(<BoardPortfolio board={board} />);
    expect(screen.getByRole('row', { name: /AAPL/ })).toHaveTextContent('AAPL20.00%20,000.00100');
    expect(screen.getByText(/Cash left \$80,000\.00 of \$100,000\.00/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: 'Risk parity' }));
    expect(screen.getByRole('row', { name: /AAPL/ })).toHaveTextContent(
      'AAPL40.00%25,000.00125per-symbol limit',
    );
    expect(screen.getByRole('row', { name: /MSFT/ })).toHaveTextContent(
      'MSFT40.00%20,000.0050per-symbol limit, exposure limit',
    );
    expect(screen.getByText(/Cash left \$75,000\.00/)).toBeInTheDocument();
  });
});
