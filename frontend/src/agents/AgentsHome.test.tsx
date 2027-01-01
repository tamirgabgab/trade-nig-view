import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { Account, AccountView, Bot, Fall, Lifecycle } from '../api/accounts.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ACCOUNT, CHANGE, VIEW } from '../test/paperAccount.ts';
import { AgentsHome } from './AgentsHome.tsx';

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
  waiting: false,
  left: null,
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

interface Home extends Partial<Lifecycle> {
  accounts?: Account[];
  views?: Record<string, Partial<AccountView> | null>;
  band?: object;
}

async function shown({ bots = [], failures = [], accounts = [], views = {}, band }: Home) {
  const evaluated = vi.fn(() => jsonResponse({ band }));
  const perAccount: Parameters<typeof stubApi>[0] = {};
  for (const [id, view] of Object.entries(views)) {
    perAccount[`/api/accounts/${id}`] =
      view === null ? { status: 500, body: { detail: 'broken' } } : { body: { ...VIEW, ...view } };
    perAccount[`/api/agents/${id}/evaluation`] = evaluated;
  }
  stubApi({
    ...perAccount,
    '/api/lifecycle': { body: { bots, failures } },
    '/api/accounts': { body: accounts },
    '/api/strategies/profiles': { body: [] },
  });
  renderWithQuery(<AgentsHome />);
  await screen.findByRole('table', { name: 'Bots by stage' });
  return { user: userEvent.setup(), evaluated };
}

describe('Every rule by its stage, and the failure log (BT4)', () => {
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
    expect(screen.getByText(/nothing fell yet/)).toBeInTheDocument();
  });

  it('goes to where the next step of each is done', async () => {
    const { user } = await shown({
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
    expect([ui().view, ui().pageTabs.agents]).toEqual(['agents', 'research']);
    await user.click(screen.getByRole('button', { name: 'Fixed' }));
    expect([ui().view, useProfileStore.getState().portfolio]).toEqual(['chart', true]);
    await user.click(screen.getByRole('button', { name: 'A model' }));
    expect(ui().agentsGo).toMatchObject({ tab: 'accounts', model: 'Swing — v1 · long only' });
    expect(useProfileStore.getState().profile).toBe('swing');
    await user.click(screen.getByRole('button', { name: 'My trend' }));
    expect(ui().rowGo).toMatchObject({ place: 'account', id: 'a1', row: null });
  });

  it('keeps every rule that fell: where, why, when and in how many runs', async () => {
    const { user } = await shown({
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
        {
          ...FALL,
          board: 'account',
          name: 'My account',
          role: null,
          stage: 'paper',
          why: 'Retired',
          tries: 0,
        },
      ],
    });
    // Folded: how many fell, and when the last one did (BT5).
    const table = screen.getByRole('table', { name: 'Failure log', hidden: true });
    expect(table).not.toBeVisible();
    await user.click(screen.getByText('Failure log: 3 rules fell, the last on 03/11/2026'));
    expect(table).toBeVisible();
    const log = within(table);
    expect(
      log.getByRole('row', {
        name: 'RSI(14) below 30 Research agent Long only — Dismissed by you 03/11/2026 Never run too few trades',
      }),
    ).toBeInTheDocument();
    expect(
      log.getByRole('row', {
        name: /^Search Portfolio Long only Cuts risk Robustness check 03\/11\/2026 4 .* \(a later run passed out of sample, on 05\/11\/2026\)$/,
      }),
    ).toBeInTheDocument();
    // An account is not a board's run (BT6).
    const account = log.getByRole('row', { name: /^My account Paper account/ });
    expect(account).not.toHaveTextContent('Never run');
  });
});

describe("Agents' Home (BT5)", () => {
  beforeEach(() => {
    useUiStore.setState({ view: 'agents', rowGo: null, agentsGo: null });
  });
  const account = (id: string, over: Partial<Account> = {}): Account => ({
    ...ACCOUNT,
    id,
    name: `Account ${id}`,
    ...over,
  });
  const paper = (id: string, over: Partial<Bot> = {}) =>
    bot({ stage: 'paper', kind: 'account', id, name: `Account ${id}`, needs: [], ...over });
  const order = (over: object) => ({
    strategy: 'M',
    symbol: 'SPY',
    action: 'open' as const,
    side: 1,
    reason: 'signal',
    decided_at: 1,
    order: 'market' as const,
    price: null,
    limit: null,
    filled: null,
    ...over,
  });

  it('lists what waits: a stopped account, a ready rule, proposals and the next orders', async () => {
    const { user } = await shown({
      accounts: [account('a1', { status: 'paused' }), account('a2')],
      bots: [
        paper('a1', {
          waiting: true,
          needs: ['Add the stop rule', 'Paused by its stop rule: resume it or retire it'],
        }),
        paper('a2', { left: 48 }),
        bot({ waiting: true, board: 'portfolio', id: 'fixed', name: 'Fixed' }),
        bot({ name: 'Not checked' }),
        bot({ stage: 'idea', kind: 'proposal', id: 'p1', name: 'One', waiting: true }),
        bot({ stage: 'idea', kind: 'proposal', id: 'p2', name: 'Two', waiting: true }),
        bot({ stage: 'idea', kind: 'proposal', id: 'p3', name: 'Approved' }),
      ],
      views: {
        a1: {},
        a2: {
          pending: [
            order({}),
            order({ symbol: 'IEF' }),
            order({ symbol: 'GLD', action: 'sell' }),
            order({ symbol: 'QQQ', order: 'limit', price: 512.3 }),
            order({ symbol: 'TLT', filled: 90 }),
          ],
        },
      },
    });
    const list = screen.getByRole('list', { name: 'Waiting for you' });
    await within(list).findByRole('button', { name: 'Account a2' });
    expect(
      within(list)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual([
      'Account a1 Paused by its stop rule: resume it or retire it.',
      'Fixed passed its board and its robustness check: open a paper account on it.',
      '2 proposals of the research agent: approve, dismiss or test as a strategy.',
      'Account a2 buys SPY, IEF at the next open; sells GLD at the next open; buys QQQ at 512.30.',
    ]);
    await user.click(within(list).getByRole('button', { name: '2 proposals' }));
    expect(useUiStore.getState().pageTabs.agents).toBe('research');
    await user.click(within(list).getByRole('button', { name: 'Account a2' }));
    expect(useUiStore.getState().rowGo).toMatchObject({ place: 'account', id: 'a2' });
  });

  it('gives each running account a row, its band asked for from 60 sessions on', async () => {
    const { evaluated } = await shown({
      accounts: [
        account('new'),
        account('old', { equity: 110_000, profit: 10_000 }),
        account('off', { status: 'stopped', changes: [CHANGE] }),
        account('gone', { status: 'retired' }),
      ],
      bots: [paper('new', { left: 60 }), paper('old', { left: 0 }), paper('off')],
      views: {
        new: { curve: [], held: [], pending: [] },
        old: { curve: [100_000, 110_000], held: [100_000, 105_000], pending: [] },
        off: { curve: [], held: [], pending: [] },
      },
      band: { status: 'ready', state: 'below' },
    });
    const table = within(screen.getByRole('table', { name: 'Paper accounts' }));
    expect(
      await table.findByRole('row', {
        name: 'Account old ₪110,000.00 +₪10,000.00 (+10.00%) +5.00% Below Reached',
      }),
    ).toBeInTheDocument();
    expect(
      table.getByRole('row', {
        name: 'Account new ₪100,000.00 No session yet — Not judged yet 60',
      }),
    ).toBeInTheDocument();
    expect(
      table.getByRole('row', { name: /^Account off Stopped Formula changed .* — — —$/ }),
    ).toBeInTheDocument();
    expect(table.getAllByRole('row')).toHaveLength(4); // the head and three: not the retired one
    expect(evaluated).toHaveBeenCalledOnce();
    expect(await screen.findByText('Nothing waits for you.')).toBeInTheDocument();
  });

  it.each([
    [{ status: 'ready', state: null }, 'Not judged yet'], // the bars are behind the sessions
    [{ status: 'none', state: null }, 'No band'],
    [{ status: 'ready', state: 'inside' }, 'Inside'],
  ])('says what the band says: %j', async (band, text) => {
    const accounts = [account('old')];
    await shown({ accounts, bots: [paper('old', { left: 0 })], views: { old: {} }, band });
    const row = screen.getByRole('row', { name: /^Account old ₪/ });
    expect(await within(row).findByText(text)).toBeInTheDocument();
  });

  it('never says that nothing waits when an account could not be read', async () => {
    await shown({
      accounts: [account('a1')],
      bots: [paper('a1', { left: 3 })],
      views: { a1: null },
    });
    expect(await screen.findByText('The orders of Account a1 could not be read.')).toBeVisible();
    expect(screen.queryByText('Nothing waits for you.')).toBeNull();
  });
});
