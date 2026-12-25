import { screen } from '@testing-library/react';

import type { Board, Ticket } from '../api/agents.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { TicketView } from './TicketView.tsx';

const TICKET = {
  symbol: 'BTC-USD',
  name: 'Bitcoin',
  action: 'hold',
  side: 1,
  reason: '',
  time: '2026-11-27',
  close: 200,
  in_sample: false,
  provisional: false,
  order: null,
  exits: null,
  size: null,
  held: null,
  evidence: {
    deflated_sharpe: 0.41,
    trials: 14,
    survives: null,
    track_bars: null,
    min_track_bars: null,
    bars_per_year: null,
    holdout_return: null,
    holdout_hold_return: null,
  },
} as unknown as Ticket;
const BOARD = {
  profile: 'position',
  model: 'v1',
  interval: '1D',
  data_until: null,
} as unknown as Board;

it("heads the ticket with the symbol's name and marks its glossary terms (FL1)", () => {
  stubApi({});
  setSymbolNames([{ symbol: 'BTC-USD', display: 'BTC' }]);
  renderWithQuery(
    <TicketView ticket={TICKET} board={BOARD} zone="UTC" onChart={vi.fn()} onModel={vi.fn()} />,
  );
  expect(screen.getByRole('heading', { name: 'BTC Bitcoin' })).toBeInTheDocument();
  expect(screen.getByText('Hold BTC')).toBeInTheDocument();
  expect(screen.getAllByRole('link').map((a) => a.textContent)).toEqual([
    'Deflated Sharpe',
    'Track record',
  ]);
});

it('puts how far its model is proven beside its expected value (BT5)', () => {
  stubApi({});
  const evidence = {
    ...TICKET.evidence,
    deflated_sharpe: 0.62,
    trials: 40,
    track_bars: 1008,
    min_track_bars: 1512,
    bars_per_year: 252,
    holdout_return: 0.08,
    holdout_hold_return: 0.05,
  };
  const ticket = { ...TICKET, expected_value: 0.4, evidence } as Ticket;
  renderWithQuery(
    <TicketView ticket={ticket} board={BOARD} zone="UTC" onChart={vi.fn()} onModel={vi.fn()} />,
  );
  const top = screen.getByLabelText('Key numbers');
  expect([...top.querySelectorAll('dt, dd')].map((x) => x.textContent)).toEqual([
    'Expected value after costs',
    '+0.40%',
    'Deflated Sharpe',
    '0.62 over 40 trials',
    'Track record',
    '4.00 years; needs 6.00 years',
    'Holdout, a year',
    '+8.00% vs buy-and-hold +5.00%',
  ]);
  // Moved, not written twice.
  for (const term of ['Expected value after costs', 'Track record', 'Holdout, a year'])
    expect(screen.getAllByText(term)).toHaveLength(1);
});
