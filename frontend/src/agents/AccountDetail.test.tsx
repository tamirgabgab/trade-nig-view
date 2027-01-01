import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Account, AccountView } from '../api/accounts.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import { captureDownloads } from '../test/downloads.ts';
import { ACCOUNT, VIEW as EMPTY } from '../test/paperAccount.ts';
import { passport } from '../test/passports.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { AccountDetail } from './AccountDetail.tsx';

const TRADE = {
  side: 'long',
  entry_time: '2026-11-03',
  entry_price: 230.123456789,
  exit_time: '2026-11-10',
  exit_price: 240.5,
  reason: 'signal',
  bars: 5,
  pnl: 123.456789,
  ret: 0.0451,
  r_multiple: null,
  mae: -0.01,
  mfe: 0.06,
  strategy: 'MA',
  symbol: 'AAPL',
  interval: '1D' as const,
};

const VIEW: AccountView = {
  ...EMPTY,
  trades: [
    { ...TRADE, open: false },
    { ...TRADE, entry_time: '2026-11-12', exit_time: '2026-11-20', open: true },
  ],
  journal: [
    {
      seq: 1,
      wall: '2026-11-03T21:16:00+00:00',
      kind: 'fill',
      known_at: 1762203600,
      provisional: false,
      symbol: 'AAPL',
      price: 230.123456789,
      detail: { equity: 100_000.5 },
    },
  ],
};

describe('AccountDetail', () => {
  it("downloads every trade, the open ones too, and the agent's journal", async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/accounts/acc1': { body: VIEW },
      '/api/symbols': { body: [] },
    });
    const files = captureDownloads();
    renderWithQuery(<AccountDetail account={ACCOUNT} onRetired={vi.fn()} />);
    await user.click(screen.getByRole('tab', { name: 'Closed trades' }));
    const panel = screen.getByRole('tabpanel');
    await user.click(
      await within(panel).findByRole('button', { name: 'Download CSV: paper trades' }),
    );
    await user.click(screen.getByRole('tab', { name: 'Journal' }));
    await user.click(screen.getByRole('button', { name: 'Download CSV: agent journal' }));
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(/^paper_Position-v1-long-short_trades_\d{4}-\d{2}-\d{2}\.csv$/),
      expect.stringMatching(/^paper_Position-v1-long-short_journal_\d{4}-\d{2}-\d{2}\.csv$/),
    ]);
    const trades = (await files.text(0)).split('\r\n');
    expect(trades.slice(1, -1)).toEqual([
      'MA,AAPL,1D,long,2026-11-03,230.123456789,2026-11-10,240.5,signal,5,123.456789,0.0451,,-0.01,0.06,false,',
      'MA,AAPL,1D,long,2026-11-12,230.123456789,2026-11-20,240.5,signal,5,123.456789,0.0451,,-0.01,0.06,true,',
    ]);
    const journal = (await files.text(1)).split('\r\n');
    expect(journal[1]).toBe(
      '1,2026-11-03T21:16:00+00:00,fill,2025-11-03T21:00:00Z,,,AAPL,,,false,,,,,,230.123456789,,"{""equity"":100000.5}",',
    );
  });

  it("shows its model's robustness check beside it (BT3)", async () => {
    const model = { edge: true, side: 'both' };
    stubApi({
      '/api/accounts/acc1': { body: VIEW },
      '/api/symbols': { body: [] },
      '/api/accounts/models/position': {
        body: [
          { ...model, name: ACCOUNT.model, passport: passport('costs') },
          { ...model, name: 'Position — v2 · long only', passport: null },
        ],
      },
    });
    renderWithQuery(<AccountDetail account={ACCOUNT} onRetired={vi.fn()} />);
    await userEvent
      .setup()
      .click(await screen.findByText(`${ACCOUNT.model}. Robustness: passed 5 of 6 tests`));
    const table = screen.getByRole('table', { name: `Robustness of ${ACCOUNT.model}` });
    expect(within(table).getByRole('row', { name: /^Costs doubled 20\.00% .* No/ })).toBeVisible();
    expect(screen.queryByText(/v2 · long only/)).not.toBeInTheDocument();
  });

  it('names the symbol of a position, an order and a closed trade, each a button (FL1)', async () => {
    const symbol = 'BTC-USD';
    const view: AccountView = {
      ...VIEW,
      positions: [
        {
          strategy: 'MA',
          symbol,
          side: 'long',
          units: 1,
          entry_time: 1762203600,
          entry_price: 100,
          price: 110,
          mark: null,
          profit: 10,
        },
      ],
      pending: [
        {
          strategy: 'MA',
          symbol,
          action: 'close',
          side: 1,
          reason: 'signal',
          decided_at: 1762203600,
          order: 'market',
          filled: null,
        },
      ],
      trades: [{ ...TRADE, symbol, open: false }],
    };
    setSymbolNames([{ symbol, display: 'BTC' }]);
    stubApi({ '/api/accounts/acc1': { body: view } });
    renderWithQuery(
      <AccountDetail account={{ ...ACCOUNT, symbols: [symbol] }} onRetired={vi.fn()} />,
    );
    expect(await screen.findByText(/₪\/\$ · BTC$/)).toBeInTheDocument();
    for (const tab of ['Positions', 'Orders waiting', 'Closed trades']) {
      await userEvent.click(screen.getByRole('tab', { name: tab }));
      const row = await screen.findByRole('rowheader', { name: 'BTC' });
      expect(within(row).getByRole('button', { name: 'BTC' })).toHaveAttribute(
        'data-symbol-menu',
        symbol,
      );
    }
  });

  it('says what it is computed with that changed, and goes on (AG11)', async () => {
    const wall = '2026-11-10T21:16:00+00:00';
    const sma = { name: 'Simple Moving Average', before: 1, after: 2 };
    const engine = { name: 'The backtest engine', before: 1, after: 2 };
    const changes = [
      { wall, moved: [sma, engine], gone: 3, added: 1200 },
      { wall: null, moved: [{ ...sma, before: 2, after: 3 }], gone: 0, added: 0 },
    ];
    const row = { seq: 2, wall, kind: 'version' as const, known_at: 1762808400 };
    const detail = { id: 'sma', from: 1, to: 2 };
    const journal = [{ ...row, provisional: false, detail }];
    stubApi({ '/api/accounts/acc1': { body: { ...VIEW, changes, journal } } });
    renderWithQuery(<AccountDetail account={{ ...ACCOUNT, changes }} onRetired={vi.fn()} />);
    expect(screen.getByText('Formula changed')).toBeInTheDocument();
    expect(screen.getByText('Live')).toBeInTheDocument();
    const [taken, waiting] = screen.getAllByRole('note').map((n) => n.textContent);
    expect(taken).toMatch(
      /^Simple Moving Average \(version 1 → 2\), The backtest engine \(version 1 → 2\) changed on 10\/11\/2026\. The account goes on:/,
    );
    expect(taken).toMatch(
      /does not decide 3, and it decides 1,200 that the journal did not have\.$/,
    );
    expect(waiting).toMatch(
      /^Simple Moving Average \(version 2 → 3\) changed since its last run\./,
    );
    expect(waiting).toMatch(/keeps what was decided before\.$/);
    await userEvent.click(screen.getByRole('tab', { name: 'Journal' }));
    expect(await screen.findByRole('cell', { name: 'sma 1 → 2' })).toBeInTheDocument();
  });

  it('retires only with a reason (BT4)', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    const onRetired = vi.fn();
    stubApi({
      '/api/accounts/acc1': { body: VIEW },
      '/api/accounts/acc1/retire': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...ACCOUNT, status: 'retired' });
      },
    });
    renderWithQuery(<AccountDetail account={ACCOUNT} onRetired={onRetired} />);
    expect(screen.getByText(/Checked from 60 sessions on; it has 0\./)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Retire' }));
    const retire = screen.getByRole('button', { name: 'Retire the account' });
    expect(retire).toBeDisabled();
    await user.type(screen.getByLabelText(/^Why, in your words/), 'It fell in March');
    await user.click(retire);
    await waitFor(() => {
      expect(onRetired).toHaveBeenCalledWith(false);
    });
    expect(sent).toEqual([{ reason: 'It fell in March' }]);
  });

  it('adds the stop rule to an account that runs without one, once confirmed (BT4)', async () => {
    const user = userEvent.setup();
    let added = 0;
    stubApi({
      '/api/accounts/acc1': { body: VIEW },
      '/api/accounts/acc1/rule': () => {
        added += 1;
        return jsonResponse(ACCOUNT);
      },
    });
    renderWithQuery(
      <AccountDetail account={{ ...ACCOUNT, stop_rule: null }} onRetired={vi.fn()} />,
    );
    await user.click(screen.getByRole('button', { name: 'Add the stop rule' }));
    const asked = within(screen.getByRole('alertdialog'));
    expect(asked.getByText(/A rule that is set cannot be removed/)).toBeInTheDocument();
    expect(added).toBe(0);
    await user.click(asked.getByRole('button', { name: 'Add the stop rule' }));
    await waitFor(() => {
      expect(added).toBe(1);
    });
  });

  it('shows what a trend portfolio buys and sells, and why it is paused (BT4)', async () => {
    const trend: Account = {
      ...ACCOUNT,
      name: 'My trend',
      portfolio: true,
      status: 'paused',
      models: ['Trend portfolio · Fixed'],
      trend: {
        way: 'fixed',
        symbols: ['SPY', 'IEF'],
        lines: [],
        until: '2016-09-30',
        record: 'r',
        role: 'risk',
        passes: true,
        robust: null,
      },
      stop_rule: { since: '2026-07-01T10:00:00Z', added: true, sessions: 75, need: 60 },
      paused_by_rule: true,
    };
    const now = {
      decided: '2026-10-30',
      next: '2026-11-30',
      legs: [
        { symbol: 'IEF', share: 40, target: 55.5, units: 12.5, move: 4.25, price: 95, ended: null },
        { symbol: 'SPY', share: 60, target: 30, units: 3, move: -1.5, price: 600, ended: null },
      ],
    };
    stubApi({ '/api/accounts/acc1': { body: { ...VIEW, ...trend, now } } });
    renderWithQuery(<AccountDetail account={trend} onRetired={vi.fn()} />);
    const table = within(await screen.findByRole('table', { name: 'Assets of the account' }));
    expect(
      table.getByRole('row', { name: 'IEF Buy 4.25 40.00% 55.50% 12.5 95.00' }),
    ).toBeInTheDocument();
    expect(table.getByRole('row', { name: /^SPY Sell 1.5 60.00% 30.00%/ })).toBeInTheDocument();
    expect(
      screen.getByText(/next rebalance is decided at the close of 30\/11\/2026/),
    ).toBeVisible();
    expect(screen.getByText(/robustness was not checked before it opened/)).toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent(/^Its stop rule paused it/);
    expect(screen.getByText(/^Stop rule, added 01\/07\/2026/)).toHaveTextContent(
      'Checked at each session’s end.',
    );
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent)).toEqual([
      'Assets',
      'Journal',
      'Track record',
    ]);
    expect(screen.queryByRole('button', { name: 'Reset' })).not.toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent('still fills at the next open');
    expect(screen.getByRole('button', { name: 'Resume' })).toHaveAttribute(
      'title',
      'Buys again from its next rebalance',
    );
    expect(screen.queryByText(/stopped trading/)).not.toBeInTheDocument();
  });

  it('a trend portfolio says what failed on the holdout and what stopped trading (BT6)', async () => {
    const trend: Account = {
      ...ACCOUNT,
      portfolio: true,
      trend: {
        way: 'fixed',
        symbols: ['SPY', 'IEF'],
        lines: [],
        until: '2016-09-30',
        record: 'r',
        role: 'risk',
        passes: true,
        holdout: false,
        robust: true,
      },
    };
    const leg = { share: 40, target: null, move: 0, price: 95, ended: '2026-10-05' };
    const now = {
      decided: '2026-10-30',
      next: '2026-11-30',
      legs: [
        { ...leg, symbol: 'IEF', units: 12.5 },
        { ...leg, symbol: 'GLD', units: 0 },
      ],
    };
    stubApi({ '/api/accounts/acc1': { body: { ...VIEW, ...trend, now } } });
    renderWithQuery(<AccountDetail account={trend} onRetired={vi.fn()} />);
    expect(await screen.findByText(/^IEF stopped trading/)).toHaveTextContent(
      'its last bar is of 05/10/2026. It stays at its last price and is sold at it at the next rebalance.',
    );
    expect(screen.getByText(/^GLD stopped trading/)).toHaveTextContent(
      'It is out of the account for good.',
    );
    expect(screen.getByText(/^On the holdout its row did not cut risk/)).toBeInTheDocument();
    expect(screen.queryByText(/a better Sharpe and a smaller fall/)).not.toBeInTheDocument();
  });

  it('a retired trend portfolio was sold, and a stopped account takes no stop rule (BT6)', async () => {
    const trend = {
      way: 'fixed',
      symbols: ['SPY'],
      lines: [],
      until: '2016-09-30',
      record: 'r',
      role: 'risk',
      passes: true,
      holdout: null,
      robust: true,
    } as const;
    const retired: Account = {
      ...ACCOUNT,
      portfolio: true,
      status: 'retired',
      trend: { ...trend, symbols: ['SPY'], lines: [] },
    };
    stubApi({ '/api/accounts/acc1': { body: { ...VIEW, ...retired, positions: [], now: null } } });
    const { unmount } = renderWithQuery(<AccountDetail account={retired} onRetired={vi.fn()} />);
    expect(screen.queryByText(/^Nothing held/)).not.toBeInTheDocument(); // not read yet
    expect(
      await screen.findByText('Nothing held: it was sold when it was retired.'),
    ).toBeInTheDocument();
    unmount();
    renderWithQuery(
      <AccountDetail
        account={{ ...ACCOUNT, status: 'stopped', stop_rule: null }}
        onRetired={vi.fn()}
      />,
    );
    expect(await screen.findByText(/The kill switch stopped it/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Add the stop rule' })).not.toBeInTheDocument();
  });
});
