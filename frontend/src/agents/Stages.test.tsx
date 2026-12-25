import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import type { Bot, Fall, Lifecycle } from '../api/accounts.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { Stages } from './Stages.tsx';

const bot = (over: Partial<Bot>): Bot => ({
  stage: 'tested',
  kind: 'rule',
  id: 'weekly_trend:long',
  board: 'long_term',
  name: 'Weekly trend',
  side: 'long',
  role: 'beat',
  needs: ['Run the robustness check', 'Open a paper account'],
  since: '2026-11-02T10:00:00Z',
  why: null,
  ...over,
});
const FALL: Fall = {
  board: 'research',
  name: 'RSI(14) below 30',
  side: 'long',
  role: null,
  stage: 'dismissed',
  why: 'too few trades',
  at: '2026-11-03T10:00:00Z',
  tries: 0,
  passed: null,
};

async function shown(lifecycle: Lifecycle) {
  stubApi({
    '/api/lifecycle': { body: lifecycle },
    '/api/strategies/profiles': { body: [] },
  });
  renderWithQuery(<Stages />);
  await screen.findByRole('table', { name: 'Bots by stage' });
  return userEvent.setup();
}

describe('Stages (BT4)', () => {
  beforeEach(() => {
    useUiStore.setState({ view: 'agents', rowGo: null, agentsGo: null });
    useProfileStore.setState({ profile: 'day', portfolio: false });
  });

  it('puts every bot in its stage with what it lacks, and a retired one with why', async () => {
    await shown({
      bots: [
        bot({}),
        bot({ stage: 'paper', kind: 'account', id: 'a1', name: 'My trend', needs: [] }),
        bot({ stage: 'retired', kind: 'account', id: 'a2', name: 'Old one', why: 'It fell' }),
      ],
      failures: [],
    });
    const table = within(screen.getByRole('table', { name: 'Bots by stage' }));
    expect(table.getAllByRole('rowheader').map((h) => h.textContent)).toEqual(
      expect.arrayContaining([
        'Ideas (0) proposed, not run on a board yet',
        'Paper accounts (1) trading on paper',
      ]),
    );
    expect(
      table.getByRole('row', {
        name: /^Weekly trend .*Long only Beats the index 02\/11\/2026 Run the robustness check\. Open/,
      }),
    ).toBeInTheDocument();
    expect(table.getByRole('row', { name: /^My trend .* Nothing: it goes on/ })).toBeVisible();
    expect(table.getByRole('row', { name: /^Old one .* It fell$/ })).toBeInTheDocument();
    expect(screen.getByText(/^Nothing fell yet/)).toBeInTheDocument();
  });

  it('goes to where the next step of each is done', async () => {
    const user = await shown({
      bots: [
        bot({ stage: 'idea', kind: 'proposal', id: 'p1', board: null, name: 'An idea' }),
        bot({ board: 'portfolio', id: 'fixed', name: 'Fixed' }),
        bot({ kind: 'model', board: 'swing', id: 'Swing — v1 · long only', name: 'A model' }),
        bot({ stage: 'paper', kind: 'account', id: 'a1', name: 'My trend' }),
      ],
      failures: [],
    });
    const ui = () => useUiStore.getState();
    await user.click(screen.getByRole('button', { name: 'An idea' }));
    expect([ui().view, ui().pageTabs.research]).toEqual(['research', 'agent']);
    await user.click(screen.getByRole('button', { name: 'Fixed' }));
    expect([ui().view, useProfileStore.getState().portfolio]).toEqual(['chart', true]);
    await user.click(screen.getByRole('button', { name: 'A model' }));
    expect(ui().agentsGo).toMatchObject({ tab: 'accounts', model: 'Swing — v1 · long only' });
    expect(useProfileStore.getState().profile).toBe('swing');
    await user.click(screen.getByRole('button', { name: 'My trend' }));
    expect(ui().rowGo).toMatchObject({ place: 'account', id: 'a1', row: null });
  });

  it('keeps every rule that fell: where, why, when and in how many runs', async () => {
    await shown({
      bots: [],
      failures: [
        FALL,
        {
          ...FALL,
          board: 'portfolio',
          name: 'Search',
          role: 'risk',
          stage: 'robustness',
          why: 'Failed: double costs.',
          tries: 4,
          passed: '2026-11-05T10:00:00Z',
        },
      ],
    });
    const log = within(screen.getByRole('table', { name: 'Failure log' }));
    expect(
      log.getByRole('row', {
        name: 'RSI(14) below 30 Research agent Long only — Dismissed by you 03/11/2026 Never run too few trades',
      }),
    ).toBeInTheDocument();
    expect(
      log.getByRole('row', {
        name: /^Search Portfolio Long only Cuts risk Robustness check 03\/11\/2026 4 .* \(a later run passed, on 05\/11\/2026\)$/,
      }),
    ).toBeInTheDocument();
  });
});
