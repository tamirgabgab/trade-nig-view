import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The Universe tab (QB4, ADR 0148), on a stubbed answer.

const answer = (loading: boolean) => ({
  as_of: '2026-08-18',
  since: '2016-01-01',
  loading,
  members: 745,
  current: 503,
  past: 242,
  loaded: loading ? 698 : 0,
  from_alpaca: loading ? 150 : 0,
  missing: loading ? 45 : 0,
  failing: loading ? 2 : 0,
  queued: loading ? 0 : 745,
  past_missing_share: loading ? 0.18595 : null,
  etfs: 40,
  etfs_loaded: 40,
  sectors: [
    { sector: 'Energy', members: 21, loaded: loading ? 21 : 0 },
    { sector: 'Information Technology', members: 73, loaded: loading ? 72 : 0 },
  ],
  unknown_sector: 242,
  missing_members: loading
    ? [{ symbol: 'TWTR', name: 'TWTR (a past member)', current: false, reason: 'no bars' }]
    : [],
});

function stub() {
  const state = { loading: false, loads: 0 };
  stubApi({
    '/api/research-universe': () => jsonResponse(answer(state.loading)),
    '/api/research-universe/load': () => {
      state.loads += 1;
      state.loading = true;
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
  return state;
}

beforeEach(() => {
  useUiStore.setState({ view: 'research' });
});

describe('the Universe tab', () => {
  it('loads nothing before Load, then shows the counts, the sectors and the missing', async () => {
    const state = stub();
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Universe' }));
    // No returns here: no total or price switch.
    expect(screen.queryByRole('radio', { name: 'Total return' })).not.toBeInTheDocument();
    expect(await screen.findByText(/Nothing loads before Load: 745 members/)).toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent('known once the load ends');
    expect(screen.queryByRole('region', { name: 'Missing members' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Load' }));
    expect(state.loads).toBe(1);
    expect(await screen.findByRole('status')).toHaveTextContent('Loaded: 698 of 745 members');
    expect(screen.queryByRole('button', { name: 'Load' })).not.toBeInTheDocument();
    expect(screen.getByLabelText('The research universe')).toHaveTextContent(
      'Members745: 503 today, 242 pastLoaded698 (150 from Alpaca)Missing45' +
        'Failing2: tried again later, an hour apart at mostETFs40 of 40 loaded',
    );
    // The survivorship limit: the share of past members missing, in words and digits.
    expect(screen.getByRole('note')).toHaveTextContent(
      '18.60% of the 242 past members are missing',
    );
    const sectors = screen.getByRole('table', { name: "Today's members by sector" });
    expect(within(sectors).getByRole('row', { name: /Information Technology/ })).toHaveTextContent(
      '7372',
    );
    expect(within(sectors).getByRole('row', { name: /Past members/ })).toHaveTextContent('242—');
    const missing = screen.getByRole('region', { name: 'Missing members' });
    expect(within(missing).getByRole('row', { name: /TWTR/ })).toHaveTextContent('In the past');
  });
});
