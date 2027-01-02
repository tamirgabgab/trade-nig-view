import { screen, within } from '@testing-library/react';

import type { Board, Ticket } from '../api/agents.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { Recommendations } from './Recommendations.tsx';

const METRICS = { cagr: 0.05, max_drawdown: -0.2 };
const BOARD = {
  profile: 'swing',
  interval: '1h',
  models: [],
  data_until: null,
  model: 'Swing — v2 · long only (does not beat buy-and-hold)',
  edge: false,
  no_edge: { fails_out_of_sample: false, fails_holdout: true, risk_fall_pct: null },
  evidence: {
    family: 'Trend',
    beat: 2,
    scored: 3,
    holdout_beat: 1,
    holdout_symbols: 3,
    median_dsr: 0.4,
    role: 'beat',
    account: { strategy: METRICS, buy_and_hold: METRICS },
    holdout_account: null,
  },
  capital: 100_000,
  cursor: 1_700_000_000,
  count: 5,
  tickets: [],
  more: 0,
  quiet: 0,
  skipped: {},
  portfolios: [],
} as unknown as Board; // only the fields the tab reads
const TICKET = {
  symbol: 'AAPL',
  name: 'Apple',
  action: 'close',
  side: 0,
  reason: 'signal',
  time: '2026-11-27',
  close: 200,
  expected_value: -0.05,
} as unknown as Ticket;

function show(board: Partial<Board>) {
  useProfileStore.setState({ profile: 'swing' });
  stubApi({
    '/api/recommendations/swing': { body: { ...BOARD, ...board } },
    '/api/accounts/boards/swing': { body: null },
    '/api/accounts': { body: [] },
  });
  renderWithQuery(<Recommendations />);
}

const evidence = (role: string | null) =>
  ({ ...BOARD.evidence, role }) as unknown as Board['evidence'];

describe('A model with no edge (AG13)', () => {
  it.each([
    [
      'beat',
      { fails_out_of_sample: false, fails_holdout: true, risk_fall_pct: null },
      'Rule: on one account of its symbols, a higher return a year than holding them, both out of sample and on the holdout. It failed on the holdout.',
    ],
    [
      'risk',
      { fails_out_of_sample: true, fails_holdout: false, risk_fall_pct: 50 },
      'Rule: on one account of its symbols, a better Sharpe than holding them and a deepest fall of at most 50.00% of holding’s, both out of sample and on the holdout. It failed out of sample.',
    ],
    [
      null,
      { fails_out_of_sample: true, fails_holdout: true, risk_fall_pct: null },
      'Rule: more than half its symbols beat holding them, both out of sample and on the holdout. It failed in both.',
    ],
    [
      'beat',
      { fails_out_of_sample: false, fails_holdout: false, risk_fall_pct: null },
      'Rule: on one account of its symbols, a higher return a year than holding them, both out of sample and on the holdout.',
    ],
  ])('says the rule of its role (%s) and where it failed', async (role, no_edge, text) => {
    show({ no_edge, evidence: evidence(role) });
    const card = await screen.findByRole('region', { name: 'No edge found: hold the index' });
    expect(within(card).getByText(/^Rule:/).textContent).toBe(text);
  });
});

it('names a Close’s number by what it is, the fee, and any other’s expected value', async () => {
  const entry = { ...TICKET, symbol: 'MSFT', action: 'hold', expected_value: 0.4 } as Ticket;
  show({ edge: true, no_edge: null, model: 'Swing — v1', tickets: [TICKET, entry] });
  const list = await screen.findByRole('list', { name: 'Recommendations' });
  expect(within(list).getByRole('button', { name: /AAPL/ })).toHaveTextContent('Fee −0.05%');
  expect(within(list).getByRole('button', { name: /MSFT/ })).toHaveTextContent('EV +0.40%');
  expect(screen.getByLabelText('Key numbers')).toHaveTextContent('Fee to get out−0.05%');
  expect(screen.queryByText('Expected value after costs')).toBeNull();
});
