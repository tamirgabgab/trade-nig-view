import { fireEvent, screen, waitFor } from '@testing-library/react';

import { renderWithQuery } from '../test/render.tsx';
import { StartPortfolioPanel } from './StartPortfolioPanel.tsx';

const MODELS: Record<string, unknown[]> = {
  position: [{ name: 'Position — v1 · long only', edge: true, side: 'long' }],
  swing: [
    { name: 'Swing — v2 · long only (does not beat buy-and-hold)', edge: false, side: 'long' },
    { name: 'Swing — v1 · long+short', edge: true, side: 'both' },
  ],
};
/** The strictest of the Position and Swing profiles' limits. */
const STRICTEST = {
  max_exposure_pct: 100,
  max_symbol_pct: 25,
  max_positions: 10,
  daily_loss_pct: 3,
  kill_drawdown_pct: 15,
};

function stub() {
  const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>((url) => {
    const profile = /\/api\/accounts\/models\/(\w+)/.exec(url)?.[1];
    const body =
      profile !== undefined
        ? (MODELS[profile] ?? [])
        : url.includes('/api/accounts/limits?profile=swing&profile=position')
          ? STRICTEST
          : { id: 'p1', name: 'Core', profile: 'swing' };
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
    );
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

describe('StartPortfolioPanel (AG4)', () => {
  it('starts the chosen models on fixed weights with the strictest limits', async () => {
    const fetch = stub();
    const onStarted = vi.fn();
    renderWithQuery(<StartPortfolioPanel onStarted={onStarted} onClose={() => undefined} />);
    fireEvent.click(screen.getByRole('button', { name: 'Start the portfolio' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Name the portfolio.');
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Core' } });
    // A model that does not beat buy-and-hold cannot be chosen.
    expect(await screen.findByLabelText(/^Swing — v2/)).toBeDisabled();
    fireEvent.click(screen.getByLabelText('Position — v1 · long only'));
    fireEvent.click(screen.getByLabelText('Swing — v1 · long+short'));
    fireEvent.click(screen.getByLabelText('Fixed: a weight a model'));
    const weight = screen.getByLabelText('Weight of Swing — v1 · long+short %');
    expect(weight).toHaveValue(50);
    fireEvent.change(weight, { target: { value: '30' } });
    fireEvent.blur(weight);
    expect(await screen.findByLabelText('Positions')).toHaveValue(10);
    fireEvent.click(screen.getByRole('button', { name: 'Start the portfolio' }));
    await waitFor(() => {
      expect(onStarted).toHaveBeenCalled();
    });
    const init = fetch.mock.calls.map((call) => call[1]).find((i) => i?.method === 'POST');
    expect(JSON.parse(typeof init?.body === 'string' ? init.body : '')).toEqual({
      name: 'Core',
      models: [
        // The models in the profiles' one order, Day first (UX3).
        { profile: 'swing', model: 'Swing — v1 · long+short', weight: 30 },
        { profile: 'position', model: 'Position — v1 · long only', weight: 50 },
      ],
      capital: 100_000,
      weighting: 'fixed',
      target_volatility_pct: 10,
      limits: STRICTEST,
    });
  });
});
