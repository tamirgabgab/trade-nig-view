import { fireEvent, screen, waitFor } from '@testing-library/react';

import { renderWithQuery } from '../test/render.tsx';
import { StartAccountPanel } from './StartAccountPanel.tsx';

const MODELS = [
  { name: 'Position — v3 · long+short', edge: true, side: 'both' },
  { name: 'Position — v2 · long only (does not beat buy-and-hold)', edge: false, side: 'long' },
  { name: 'Position — v1 · long only', edge: true, side: 'long' },
];

/** The Position profile's limits (AG4). */
const LIMITS = {
  max_exposure_pct: 100,
  max_symbol_pct: 25,
  max_positions: 12,
  daily_loss_pct: null,
  kill_drawdown_pct: 20,
};

function stub() {
  const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>((url) => {
    const body = url.includes('/api/accounts/models/')
      ? MODELS
      : url.includes('/api/accounts/limits?profile=position')
        ? LIMITS
        : { id: 'a1', name: 'Position account', profile: 'position' };
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
    );
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

function panel(onStarted = vi.fn()) {
  renderWithQuery(
    <StartAccountPanel
      profile="position"
      label="Position"
      onStarted={onStarted}
      onClose={() => undefined}
    />,
  );
  return onStarted;
}

describe('StartAccountPanel (AG2)', () => {
  it("opens on the newest model's side, and a side lists only its models", async () => {
    stub();
    panel();
    const model = screen.getByLabelText('Model');
    await waitFor(() => {
      expect(model).toHaveValue('Position — v3 · long+short');
    });
    expect(screen.getByLabelText('Long and short')).toBeChecked();
    fireEvent.click(screen.getByLabelText('Long only'));
    // The newest with an edge; the one without cannot be chosen.
    expect(model).toHaveValue('Position — v1 · long only');
    const options = screen.getAllByRole('option');
    expect(options.map((o) => o.textContent)).toEqual([MODELS[1]?.name, MODELS[2]?.name]);
    expect(options[0]).toBeDisabled();
    fireEvent.click(screen.getByLabelText('Short only'));
    expect(model).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Start the account' }));
    expect(screen.getByRole('alert')).toHaveTextContent('No Position model of this side');
  });

  it('starts the chosen model with the shekels and the limits, the profile’s changed', async () => {
    const fetch = stub();
    const onStarted = panel();
    await waitFor(() => {
      expect(screen.getByLabelText('Model')).toHaveValue('Position — v3 · long+short');
    });
    // The profile's limits; its daily loss is off: turned on, a default of its own.
    expect(await screen.findByLabelText('Positions')).toHaveValue(12);
    expect(screen.getByText('Daily loss: off')).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText('Daily loss limit'));
    expect(screen.getByLabelText('Daily loss %')).toHaveValue(3);
    fireEvent.click(screen.getByLabelText('Kill switch limit'));
    expect(screen.getByText('Kill switch: off')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Start the account' }));
    await waitFor(() => {
      expect(onStarted).toHaveBeenCalled();
    });
    const init = fetch.mock.calls.map((call) => call[1]).find((i) => i?.method === 'POST');
    expect(JSON.parse(typeof init?.body === 'string' ? init.body : '')).toEqual({
      profile: 'position',
      model: 'Position — v3 · long+short',
      capital: 100_000,
      limits: { ...LIMITS, daily_loss_pct: 3, kill_drawdown_pct: null },
    });
  });

  it('does not start on an amount it refused: the field takes the focus (UX2)', async () => {
    const fetch = stub();
    panel();
    const amount = await screen.findByLabelText('Amount ₪');
    fireEvent.change(amount, { target: { value: '0' } });
    fireEvent.blur(amount);
    fireEvent.click(screen.getByRole('button', { name: 'Start the account' }));
    expect(fetch.mock.calls.some((call) => call[1]?.method === 'POST')).toBe(false);
    expect(amount).toHaveFocus();
  });
});
