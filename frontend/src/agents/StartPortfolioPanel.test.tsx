import { fireEvent, screen, waitFor } from '@testing-library/react';

import { AGENTS_DEFAULTS } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { passport } from '../test/passports.ts';
import { renderWithQuery } from '../test/render.tsx';
import { StartPortfolioPanel } from './StartPortfolioPanel.tsx';

const MODELS: Record<string, unknown[]> = {
  position: [{ name: 'Position — v1 · long only', edge: true, side: 'long', passport: passport() }],
  swing: [
    { name: 'Swing — v2 · long only (does not beat buy-and-hold)', edge: false, side: 'long' },
    { name: 'Swing — v1 · long+short', edge: true, side: 'both', passport: null },
  ],
};
/** The strictest of the Position and Swing profiles' limits (Settings › Agents' at first). */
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
        : { id: 'p1', name: 'Core', profile: 'swing' };
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
    );
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

beforeEach(() => {
  useSettingsStore.setState({ agents: AGENTS_DEFAULTS });
});

describe('StartPortfolioPanel (AG4)', () => {
  it('starts the chosen models on fixed weights with the strictest limits', async () => {
    const fetch = stub();
    // Settings' target is risk parity's only: fixed weights send the app's (and keep the hash)
    useSettingsStore.setState({ agents: { ...AGENTS_DEFAULTS, target_volatility_pct: 12 } });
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
    // Swing's robustness was never checked: told, and ticked before the start (BT3).
    fireEvent.click(screen.getByRole('button', { name: 'Start the portfolio' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Tick the robustness warning first.');
    expect(screen.getByRole('note', { name: 'Robustness warning' })).toHaveTextContent(
      /^Swing — v1/,
    );
    fireEvent.click(screen.getByLabelText('I have seen this'));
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
      stop_below_band: true,
    });
  });
});
