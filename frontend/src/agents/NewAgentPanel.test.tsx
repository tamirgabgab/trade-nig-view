import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';

import { CALCULATIONS_DEFAULTS, DEFAULT_CALC } from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { NewAgentPanel } from './NewAgentPanel.tsx';

const MODEL = 'Position — v1 · long only';

it.each([
  [true, { ...DEFAULT_CALC, risk_free_pct: 2, cash_interest: true }],
  [false, DEFAULT_CALC],
])('takes Settings’ interest on idle cash, as an account does (BT1): %s', async (on, calc) => {
  useSettingsStore
    .getState()
    .set({ calculations: { ...CALCULATIONS_DEFAULTS, cash_interest: on } });
  const posted: unknown[] = [];
  stubApi({
    '/api/strategies': () =>
      jsonResponse({ saved: [{ name: MODEL, profile: 'position' }], examples: [], python: [] }),
    [`/api/strategies/${encodeURIComponent(MODEL)}`]: () =>
      jsonResponse({ model: { symbols: ['AAPL'] } }),
    '/api/agents': (_url, init) => {
      posted.push(JSON.parse(init?.body as string));
      return jsonResponse({ id: 'a1' });
    },
  });
  const user = userEvent.setup();
  renderWithQuery(<NewAgentPanel onCreated={() => undefined} onClose={() => undefined} />);
  await user.type(screen.getByLabelText('Name'), 'Replay');
  await screen.findByRole('option', { name: MODEL });
  await user.selectOptions(screen.getByLabelText('Model'), MODEL);
  await screen.findByText(/Its symbols/);
  const start = screen.getByLabelText('Start');
  fireEvent.change(start, { target: { value: '02/01/2020' } });
  fireEvent.blur(start);
  await user.click(screen.getByRole('button', { name: 'Create the agent' }));
  await waitFor(() => {
    expect(posted).toHaveLength(1);
  });
  expect(posted[0]).toMatchObject({ definition: { settings: { calc } } });
});
