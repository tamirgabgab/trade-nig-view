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
