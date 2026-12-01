import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { useFoldStore } from '../store/foldStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { REGIME_BODY } from '../test/regimeBody.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { RISK_BODY } from '../test/riskBody.ts';
import { RegimePanel } from './RegimePanel.tsx';
import { RiskPanel } from './RiskPanel.tsx';

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

beforeEach(() => {
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  useFoldStore.setState({
    open: { regime: false, forecast: false, risk: false, volatility: false, trade_plan: false },
  });
});

describe('the verdict panels (G2)', () => {
  it('open on the card, keep the details folded until asked, and remember the fold', async () => {
    stubFetchJson(200, RISK_BODY);
    renderWithQuery(<RiskPanel />);
    const card = await screen.findByRole('region', { name: 'Headline' });
    expect(card).toHaveTextContent('5.00%');
    expect(card).toHaveTextContent('Backtest: rejected at 5 %');
    expect(screen.queryByRole('table', { name: 'VaR and ES by method' })).toBeNull();
    fireEvent.click(screen.getByText('Details'));
    await waitFor(() => {
      expect(useFoldStore.getState().open.risk).toBe(true);
    });
    const table = screen.getByRole('table', { name: 'VaR and ES by method' });
    // The card and the table read the same selects (one set, above the card).
    expect(screen.getAllByLabelText('Horizon')).toHaveLength(1);
    fireEvent.change(screen.getByLabelText('Horizon'), { target: { value: 'week' } });
    expect(within(table).getByRole('row', { name: /Normal/ })).toHaveTextContent('10.00%');
    // The week has no FHS estimate: no card, the heading instead.
    expect(screen.queryByRole('region', { name: 'Headline' })).toBeNull();
  });

  it("shows the replay cursor's verdict, never a later one, while a step back loads", async () => {
    let release: (() => void) | null = null;
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (!url.includes('origin=')) return Promise.resolve(json(REGIME_BODY));
        // The earlier bar's answer waits until the test releases it.
        return new Promise<Response>((resolve) => {
          release = () => {
            resolve(json({ ...REGIME_BODY, label: 'random', last_time: '2026-06-01' }));
          };
        });
      }),
    );
    renderWithQuery(<RegimePanel />);
    expect(await screen.findByText('Trending · wild')).toBeVisible();
    act(() => {
      useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2026-06-01' });
    });
    await waitFor(() => {
      expect(screen.queryByText('Trending · wild')).toBeNull();
    });
    expect(screen.queryByRole('region', { name: 'Headline' })).toBeNull();
    await waitFor(() => {
      expect(release).not.toBeNull();
    });
    act(() => {
      release?.();
    });
    expect(await screen.findByText('Random · wild')).toBeVisible();
  });
});
