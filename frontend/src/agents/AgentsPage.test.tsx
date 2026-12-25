import { screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { AgentsPage } from './AgentsPage.tsx';

const saved = (name: string, profile: string, model: boolean, updated_at: string) => ({
  name,
  revision: 1,
  updated_at,
  kind: 'rules',
  profile,
  model,
});

function stub() {
  stubApi({
    '/api/strategies': () =>
      jsonResponse({
        saved: [
          saved('Mine', 'day', false, '2026-12-05T10:00:00Z'),
          saved('Swing — v1 · long only', 'swing', true, '2026-12-01T10:00:00Z'),
          saved('Long-term — v2 · long only', 'long_term', true, '2026-12-03T10:00:00Z'),
        ],
        examples: [],
        python: [],
      }),
    '/api/accounts': () => jsonResponse([]),
    '/api/accounts/models/long_term': () =>
      jsonResponse([{ name: 'Long-term — v2 · long only', edge: true, side: 'long' }]),
  });
}

describe('AgentsPage (UX6)', () => {
  beforeEach(() => {
    useUiStore.setState({
      view: 'agents',
      agentsGo: null,
      pageTabs: { agents: 'recommendations' },
    });
  });

  it("opens on the newest model's profile when the current one has none", async () => {
    stub();
    useProfileStore.getState().setProfile('day');
    renderWithQuery(<AgentsPage className={undefined} />);
    await waitFor(() => {
      expect(useProfileStore.getState().profile).toBe('long_term');
    });
  });

  it('keeps a profile that has a model', async () => {
    stub();
    useProfileStore.getState().setProfile('swing');
    renderWithQuery(<AgentsPage className={undefined} />);
    await screen.findByRole('tab', { name: 'Recommendations' });
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(useProfileStore.getState().profile).toBe('swing');
  });

  it("goes to Accounts with the start panel on a saved model's", async () => {
    stub();
    useProfileStore.getState().setProfile('long_term');
    useUiStore.getState().openAgents({ tab: 'accounts', model: 'Long-term — v2 · long only' });
    renderWithQuery(<AgentsPage className={undefined} />);
    expect(await screen.findByRole('tab', { name: 'Accounts' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    await waitFor(() => {
      expect(screen.getByLabelText('Model')).toHaveValue('Long-term — v2 · long only');
    });
    expect(useUiStore.getState().agentsGo).toBeNull();
  });
});
