import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Account, AccountView } from '../api/accounts.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import { captureDownloads } from '../test/downloads.ts';
import { passport } from '../test/passports.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { AccountDetail } from './AccountDetail.tsx';

const ACCOUNT: Account = {
  id: 'acc1',
  name: 'Position — v1 · long+short',
  profile: 'position',
  portfolio: false,
  model: 'Position — v1 · long+short',
  models: ['Position — v1 · long+short'],
  side: 'both',
  symbols: ['AAPL'],
  weighting: 'equal',
  limits: null,
  status: 'live',
  start: '2026-11-02',
  created: '2026-10-30T21:00:00Z',
  capital: 100_000,
  rate0: 3.7,
  rate0_day: '2026-10-30',
  dollars: 27_027.027027027027,
  cursor: null,
  retired: null,
  rate: null,
  rate_day: null,
  equity: null,
  profit: null,
  trading: null,
  dollar: null,
};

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
  ...ACCOUNT,
  time: [],
  curve: [],
  held: [],
  today: null,
  provisional: false,
  live_equity: null,
  positions: [],
  pending: [],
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
  late: [],
  risk: null,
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
});
