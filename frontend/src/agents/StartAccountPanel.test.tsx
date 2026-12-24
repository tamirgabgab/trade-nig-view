import { fireEvent, screen, waitFor } from '@testing-library/react';

import { jsonResponse, renderWithQuery } from '../test/render.tsx';
import { StartAccountPanel } from './StartAccountPanel.tsx';
import { AGENTS_DEFAULTS } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';

const MODELS = [
  { name: 'Position — v3 · long+short', edge: true, side: 'both' },
  { name: 'Position — v2 · long only (does not beat buy-and-hold)', edge: false, side: 'long' },
  { name: 'Position — v1 · long only', edge: true, side: 'long' },
];

/** The Position profile's limits (AG4; Settings › Agents' at first). */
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
      : { id: 'a1', name: 'Position account', profile: 'position' };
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
    // Said before the click (UX6): the button is disabled, its reason beside it.
    expect(screen.getByRole('button', { name: 'Start the account' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Start the account' })).toHaveAccessibleDescription(
      'No Position model of this side beats buy-and-hold or cuts risk: save one from its leaderboard.',
    );
  });

  it('says that a model that cuts risk is not expected to beat holding (BT1)', async () => {
    const risk = { name: 'Position — v4 · long only · cuts risk', edge: true, side: 'long' };
    vi.stubGlobal('fetch', () => Promise.resolve(jsonResponse([risk, ...MODELS])));
    panel();
    await waitFor(() => {
      expect(screen.getByLabelText('Model')).toHaveValue(risk.name);
    });
    expect(screen.getByText(/not expected to beat holding/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Start the account' })).toBeEnabled();
    fireEvent.change(screen.getByLabelText('Model'), {
      target: { value: 'Position — v1 · long only' },
    });
    expect(screen.queryByText(/not expected to beat holding/)).not.toBeInTheDocument();
  });

  it('opens on the model it was asked for (UX6), and Esc closes it', async () => {
    stub();
    const onClose = vi.fn();
    renderWithQuery(
      <StartAccountPanel
        profile="position"
        label="Position"
        model="Position — v1 · long only"
        onStarted={() => undefined}
        onClose={onClose}
      />,
    );
    await waitFor(() => {
      expect(screen.getByLabelText('Model')).toHaveValue('Position — v1 · long only');
    });
    expect(screen.getByLabelText('Long only')).toBeChecked();
    // Agents is hidden (still mounted): Esc is the chart's, not this panel's.
    useUiStore.setState({ view: 'chart' });
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).not.toHaveBeenCalled();
    useUiStore.setState({ view: 'agents' });
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalled();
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
    await waitFor(() => {
      expect(screen.getByLabelText('Model')).toHaveValue('Position — v3 · long+short');
    });
    fireEvent.change(amount, { target: { value: '0' } });
    fireEvent.blur(amount);
    fireEvent.click(screen.getByRole('button', { name: 'Start the account' }));
    expect(fetch.mock.calls.some((call) => call[1]?.method === 'POST')).toBe(false);
    expect(amount).toHaveFocus();
  });

  it('opens on Settings › Agents and saves its values there (DEF7)', async () => {
    stub();
    useSettingsStore.setState({ agents: { ...AGENTS_DEFAULTS, account_capital: 50_000 } });
    panel();
    const amount = screen.getByLabelText('Amount ₪');
    expect(amount).toHaveValue(50000);
    fireEvent.change(amount, { target: { value: '70000' } });
    fireEvent.blur(amount);
    fireEvent.click(screen.getByRole('checkbox', { name: 'Kill switch limit' }));
    fireEvent.click(screen.getByRole('button', { name: 'Save as my default' }));
    const saved = useSettingsStore.getState().agents;
    expect(saved.account_capital).toBe(70_000);
    expect(saved.limits.position.kill_drawdown_pct).toBeNull();
    expect(saved.limits.day).toEqual(AGENTS_DEFAULTS.limits.day);
    fireEvent.click(screen.getByRole('button', { name: 'Reset to app default' }));
    expect(useSettingsStore.getState().agents).toEqual(AGENTS_DEFAULTS);
    await waitFor(() => {
      expect(screen.getByLabelText('Amount ₪')).toHaveValue(100000);
    });
  });
});
