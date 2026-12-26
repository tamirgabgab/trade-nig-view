import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { SymbolPageData } from '../api/symbolPage.ts';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { boardRow } from '../test/boardBody.ts';
import { NEWS_BODY } from '../test/newsBody.ts';
import { QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { SymbolPage } from './SymbolPage.tsx';

const at = (iso: string) => Date.parse(iso) / 1000;

const ACCOUNTS = [
  { id: 1, name: 'Broker', currency: 'USD', kind: 'brokerage' },
  { id: 2, name: 'Bank', currency: 'ILS', kind: 'brokerage' },
  { id: 3, name: 'Plan', currency: 'USD', kind: 'model' },
];
const holding = (account_id: number, more: object = {}) => ({
  account_id,
  symbol: 'aapl.us',
  name: null,
  has_bars: true,
  chart_symbol: 'AAPL',
  model: false,
  currency: 'USD',
  units: 10,
  cost: 1000,
  average_cost: 100,
  cost_ils: 3500,
  average_cost_ils: 350,
  lots: [],
  ...more,
});
const now = (account_id: number, more: object = {}) => ({
  account_id,
  symbol: 'aapl.us',
  price: 120,
  currency: 'USD',
  value: 4200,
  weight_pct: 40,
  day: null,
  gain: 700,
  gain_pct: 20,
  ...more,
});
const transaction = (id: number, day: string, more: object = {}) => ({
  id,
  account_id: 1,
  day,
  kind: 'buy',
  currency: 'USD',
  symbol: 'aapl.us',
  units: 2,
  price: 100,
  amount: 200,
  ratio: null,
  note: '',
  ...more,
});
const message = (id: number) => ({
  id,
  created: at('2026-11-19T18:00:00Z') - id,
  kind: 'alert',
  title: `AAPL crossed ${String(200 + id)}`,
  body: '',
  link: { symbol: 'AAPL', view: null, tab: null, settings: null },
  read: false,
});
const decision = (id: string, symbol: string, more: object = {}) => ({
  id,
  decision: {
    symbol,
    side: 'long',
    entered: true,
    time: at('2026-11-10T20:00:00Z'),
  },
  outcome: { code: 'target', r: 2 },
  void: null,
  additions: [],
  ...more,
});

const PAGE = {
  names: ['aapl.us'],
  fired: [1, 2, 3, 4, 5, 6].map(message),
  fired_count: 240,
  kept_from: at('2026-10-01T10:00:00Z'),
  watched: [
    boardRow({ key: 'w|AAPL', alert_id: 'w', symbol: 'AAPL', title: 'Any gap up', state: 'met' }),
  ],
} as unknown as SymbolPageData;

let body: Record<string, unknown>;

const show = (symbol?: string) => {
  useUiStore.setState({ view: 'symbol', pageTabs: symbol === undefined ? {} : { symbol } });
  return renderWithQuery(<SymbolPage className={undefined} />);
};
const card = (name: string | RegExp) => screen.findByRole('group', { name });
const cells = (row: HTMLElement) =>
  [...row.querySelectorAll('th, td')].map((c) => c.textContent.trim());

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
  useChartStore.setState({ symbol: 'AAPL' });
  useWatchlistStore.setState({ active: 'Tech' });
  body = {
    '/api/symbol-page': PAGE,
    '/api/symbols': SYMBOLS,
    '/api/quotes': QUOTES,
    '/api/wall': [
      { symbol: 'AAPL', change: 0.25, since: '2025-11-20', closes: [1, 2, 3], candles: [] },
    ],
    '/api/calendar': {
      events: [{ date: '2098-01-28', kind: 'earnings', symbol: 'AAPL', name: '', detail: {} }],
      pending: [],
    },
    '/api/ledger/accounts': ACCOUNTS,
    '/api/ledger/holdings': {
      holdings: [
        holding(1),
        holding(2, { units: 5, cost_ils: 2000 }),
        holding(3, { model: true, units: 999 }),
        holding(1, { symbol: 'TSLA', chart_symbol: 'TSLA' }),
      ],
      cash: [],
      balances: [],
      warnings: [],
    },
    '/api/ledger/overview': {
      total: {},
      accounts: {},
      holdings: [now(1), now(2, { value: 2100, gain: 100, gain_pct: 5 }), now(3)],
    },
    '/api/ledger/transactions': [
      transaction(9, '2098-01-04'),
      transaction(8, '2026-11-12', { kind: 'split', units: null, amount: null, ratio: 4 }),
      ...[7, 6, 5, 4].map((id) => transaction(id, `2026-10-0${String(id)}`)),
      transaction(3, '2026-10-01', { symbol: 'TSLA' }),
    ],
    '/api/ledger/theses': {
      symbols: [
        {
          symbol: 'aapl.us',
          held: true,
          bought: '2024-02-05',
          versions: [
            { written: '2025-04-01', why: 'Still cheap', sell_when: 'Dear', review: '2026-04-01' },
          ],
        },
      ],
      next_review: '2099-01-05',
    },
    '/api/journal': {
      entries: [decision('d1', 'AAPL'), decision('d2', 'TSLA')],
      stats: null,
      lessons: [],
    },
    '/api/symbol-notes': {
      notes: [{ symbol: 'AAPL', note: 'Watch the margin', updated_at: '2026-11-01T10:00:00Z' }],
    },
    '/api/alerts': alertsBody(0, [], [PRICE_ALERT, { ...PRICE_ALERT, id: 'a2', symbol: 'TSLA' }]),
    '/api/news': NEWS_BODY,
    '/api/accounts/fills': [],
    '/api/backtest/runs': [],
    '/api/watchlists/holdings': { watchlists: [] },
    '/api/watchlists': {
      watchlists: [
        {
          name: 'Tech',
          revision: 1,
          updated_at: '',
          sections: [{ title: 'All', symbols: ['TSLA', 'AAPL', '^GSPC'] }],
        },
      ],
    },
  };
  stubApi(
    Object.fromEntries(
      Object.keys(body).map((path) => [path, () => Promise.resolve(Response.json(body[path]))]),
    ),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  setAmountsHidden(false);
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

test('what is held: a row an account by the Holdings numbers, a Model’s out of the total', async () => {
  show('AAPL');
  const table = await screen.findByRole('table', { name: 'What you hold' });
  await waitFor(() => {
    expect(within(table).getByRole('row', { name: /^Broker/ })).toHaveTextContent('₪4,200.00');
  });
  expect(within(table).getAllByRole('row').slice(1).map(cells)).toEqual([
    ['Broker', '10.00', '$100.00', '₪3,500.00', '₪4,200.00', '+₪700.00', '+20.00%'],
    ['Bank', '5.00', '$100.00', '₪2,000.00', '₪2,100.00', '+₪100.00', '+5.00%'],
    ['Plan Model', '999.00', '$100.00', '₪3,500.00', '₪4,200.00', '+₪700.00', '+20.00%'],
    ['Total', '15.00', '', '₪5,500.00', '₪6,300.00', '+₪800.00', '+14.55%'],
  ]);
});

test('its thesis, transactions and decisions are found by the ledger’s own spelling', async () => {
  const user = userEvent.setup();
  show('AAPL');
  const thesis = await card('Thesis');
  expect(await within(thesis).findByText('Still cheap')).toBeVisible();
  expect(thesis).toHaveTextContent('What would make me sell: Dear');
  expect(within(thesis).getByText('Due')).toBeVisible();

  const did = await card('What you did · 7');
  const first = within(did).getAllByRole('listitem');
  expect(first).toHaveLength(5);
  expect(first[0]).toHaveTextContent('04/01/2098');
  expect(first[1]).toHaveTextContent('12/11/2026Split, Broker ×4');
  expect(first[2]).toHaveTextContent('10/11/2026Decision: longEnteredTarget+2.00R');
  await user.click(within(first[2] as HTMLElement).getByRole('button'));
  expect(useUiStore.getState().rowGo).toMatchObject({ place: 'journal', id: 'd1' });
  await user.click(
    within(did).getByRole('button', { name: 'Show all 7 transactions and decisions' }),
  );
  expect(within(did).getAllByRole('listitem')).toHaveLength(7);
  await user.click(within(first[1] as HTMLElement).getByRole('button'));
  expect(useUiStore.getState()).toMatchObject({ view: 'day', pageTabs: { day: '2026-11-12' } });
  // One dated ahead has no page of its day.
  expect('2098-01-04' > localToday()).toBe(true);
  await user.click(within(first[0] as HTMLElement).getByRole('button'));
  expect(useUiStore.getState()).toMatchObject({
    view: 'portfolio',
    pageTabs: { portfolio: 'holdings' },
  });
});

test('its note, alerts, what fired and headlines, each opening its own place', async () => {
  const user = userEvent.setup();
  show('AAPL');
  const note = await card('Your note');
  expect(await within(note).findByText('Watch the margin')).toBeVisible();
  await user.click(within(note).getByRole('button', { name: 'Edit note' }));
  expect(useUiStore.getState()).toMatchObject({ modal: 'symbolNote', symbolSeed: 'AAPL' });

  const alerts = await card('Alerts and watchers');
  const own = await within(alerts).findByRole('button', { name: /AAPL crossing up 200/ });
  expect(own.closest('li')).toHaveTextContent('Active · only once');
  // A list's watcher covers it: shown, and changed only at its own place.
  await user.click(await within(alerts).findByRole('button', { name: /Any gap up/ }));
  expect(useUiStore.getState().view).toBe('board');
  expect(within(alerts).getByText('What fired · 240')).toBeVisible();
  expect(alerts).toHaveTextContent('keeps messages from 01/10/2026. The newest 6 are listed.');
  await user.click(within(alerts).getByRole('button', { name: 'Create alert' }));
  expect(useUiStore.getState()).toMatchObject({ modal: 'alert', symbolSeed: 'AAPL' });

  const news = await card('Headlines');
  const links = await within(news).findAllByRole('link');
  expect(links.map((l) => l.textContent)).toEqual([
    'After hours',
    'Apple guides up',
    'Apple beats',
  ]);
  expect(await screen.findByText('No paper account traded it.')).toBeVisible();
  expect(await screen.findByText('No saved backtest on it.')).toBeVisible();
});

test('never held, and the parts with nothing each say so', async () => {
  show('^GSPC');
  body['/api/symbol-page'] = { ...PAGE, names: [], fired: [], fired_count: 0, kept_from: null, watched: [] }; // prettier-ignore
  body['/api/calendar'] = { events: [], pending: [] };
  expect(await screen.findByText('Not held.')).toBeVisible();
  for (const line of [
    'None written.',
    'No transaction and no decision.',
    'No alert and no watcher.',
    'No known event in the next 3 months',
  ])
    expect((await screen.findAllByText(line))[0]).toBeVisible();
  expect(await card('Headlines')).toHaveTextContent('offered for US stocks and ETFs');
  expect(await card('Alerts and watchers')).toHaveTextContent('holds no message yet');
});

test('sold in full: its line of what made the profit, from the Decisions answer', async () => {
  body['/api/ledger/holdings'] = { holdings: [], cash: [], balances: [], warnings: [] };
  // A dividend dated ahead changes nothing: it is sold already.
  body['/api/ledger/transactions'] = [
    transaction(1, '2026-10-01'),
    transaction(2, '2026-10-02', { kind: 'sell' }),
    transaction(3, '2098-01-04', { kind: 'dividend' }),
  ];
  const made = { kind: 'holding', account_id: null, value: 0, dividends: 5, fees: -3 };
  body['/api/ledger/decisions'] = {
    years: [],
    contributions: [
      { ...made, name: 'aapl.us', total: 102, price: 70, dollar: 30 },
      { ...made, name: 'TSLA', total: 999, price: 999, dollar: 0 },
    ],
  };
  stubApi(
    Object.fromEntries(
      Object.keys(body).map((path) => [path, () => Promise.resolve(Response.json(body[path]))]),
    ),
  );
  show('AAPL');
  const table = await screen.findByRole('table', { name: 'What it made' });
  expect(within(table).getAllByRole('row').slice(1).map(cells)).toEqual([
    ['aapl.us', '+₪70.00', '+₪30.00', '₪5.00', '−₪3.00', '+₪102.00'],
  ]);
  expect(await card('What you hold')).toHaveTextContent('Not held now: sold in full.');
});

const refuse = (...paths: string[]) => {
  stubApi(
    Object.fromEntries(
      Object.keys(body).map((path) => [
        path,
        () =>
          Promise.resolve(
            paths.includes(path)
              ? Response.json({ title: 'Broken', detail: `${path} broke` }, { status: 422 })
              : Response.json(body[path]),
          ),
      ]),
    ),
  );
};

test('headlines already downloaded stay listed with no provider now, as in the News tab', async () => {
  body['/api/news'] = { ...NEWS_BODY, offered: false };
  show('AAPL');
  expect(await within(await card('Headlines')).findAllByRole('link')).toHaveLength(3);
});

test('no total of numbers that are not known', async () => {
  refuse('/api/ledger/overview');
  show('AAPL');
  const table = await screen.findByRole('table', { name: 'What you hold' });
  expect(await screen.findByText(/^Today’s numbers could not be read: .*broke$/)).toBeVisible();
  expect(within(table).getAllByRole('row').slice(1).map(cells).map((r) => r[4])).toEqual(['—', '—', '—']); // prettier-ignore
});

test('a part that could not be read says so: not empty, and not reading for ever', async () => {
  body['/api/ledger/holdings'] = { holdings: [], cash: [], balances: [], warnings: [] };
  body['/api/alerts'] = alertsBody(0, [], []);
  refuse('/api/symbol-page', '/api/symbol-notes');
  show('AAPL');
  expect(await screen.findByText(/^The thesis could not be read: /)).toBeVisible();
  expect(await screen.findByText(/^The note could not be read: /)).toBeVisible();
  expect(await screen.findByText(/^The lists’ watchers and what fired could not/)).toBeVisible();
  expect(await screen.findByText('Not held. Whether it was before could not be read.')).toBeVisible(); // prettier-ignore
  // Its decisions are known: listed, uncounted, beside what is missing.
  const did = await card('What you did');
  expect(await within(did).findByText('Decision: long')).toBeVisible();
  expect(did).toHaveTextContent('The transactions could not be read: ');
  await waitFor(() => {
    expect(screen.queryByText(/^Reading/)).toBeNull();
  });
  for (const empty of ['Not held.', 'None written.', 'No alert and no watcher.'])
    expect(screen.queryByText(empty)).toBeNull();
});

test('a sale dated ahead is not told as one made', async () => {
  body['/api/ledger/holdings'] = { holdings: [], cash: [], balances: [], warnings: [] };
  body['/api/ledger/transactions'] = [
    transaction(1, '2026-10-01'),
    transaction(2, '2098-01-04', { kind: 'sell' }),
  ];
  body['/api/ledger/decisions'] = { years: [], contributions: [] };
  refuse();
  show('AAPL');
  const held = await card('What you hold');
  await within(held).findByText(/^Not held once the sale you dated ahead is counted/);
  expect(held).not.toHaveTextContent('sold in full');
});

test('a paper trade on a daily bar has its day, one inside a day its hour', async () => {
  const fill = { account: 'a', name: 'Long', action: 'entry', side: 1, price: 5, strategy: null, win: null }; // prettier-ignore
  body['/api/accounts/fills'] = [
    { ...fill, seq: 1, time: at('2026-11-10'), interval: '1D' },
    { ...fill, seq: 2, time: at('2026-11-09T15:00:00Z'), interval: '1h' },
  ];
  useSettingsStore.setState((s) => ({ timeZone: 'America/New_York', dates: s.dates }));
  show('AAPL');
  fireEvent.click(await screen.findByText('Paper accounts’ trades · 2'));
  const rows = screen.getAllByRole('button', { name: /^(?=.*Long: Entry)/ });
  expect(rows[0]).toHaveTextContent('10/11/2026');
  expect(rows[0]).not.toHaveTextContent(':00');
  expect(rows[1]).toHaveTextContent('10:00');
});

test('the arrows go over the open watchlist in its order, and each symbol is an address', async () => {
  const user = userEvent.setup();
  show('aapl'); // as typed in an address
  const next = await screen.findByRole('button', { name: 'Next symbol' });
  await waitFor(() => {
    expect(next).toHaveAttribute('title', 'SPX, in Tech');
  });
  await user.click(next);
  expect(useUiStore.getState().pageTabs.symbol).toBe('^GSPC');
  await waitFor(() => {
    expect(next).toHaveAttribute('aria-disabled', 'true');
  });
  expect(next).toHaveAttribute('title', 'The last symbol of Tech');
  await user.click(next);
  expect(useUiStore.getState().pageTabs.symbol).toBe('^GSPC');
  await user.click(screen.getByRole('button', { name: 'Change symbol' }));
  expect(useUiStore.getState().modal).toBe('symbolPage');
  act(() => {
    useUiStore.getState().openPage('symbol', 'NOPE');
  });
  expect(await screen.findByText(/^ChartLab has no symbol NOPE/)).toBeVisible();
});

test('a replay of the symbol: nothing of the page, by its address too, until it ends', async () => {
  useReplayStore.setState({ mode: 'on', symbol: 'AAPL' });
  show('AAPL');
  expect(await screen.findByText(/^A bar replay of AAPL is on/)).toBeVisible();
  expect(screen.queryByRole('group')).toBeNull();
  act(() => {
    useReplayStore.setState({ mode: 'off' });
  });
  expect(await card('What you hold')).toBeVisible();
});

test('hidden amounts: no money on the page and no cost line', async () => {
  show('AAPL');
  await screen.findByText(/your average cost/);
  await screen.findByRole('table', { name: 'What you hold' });
  act(() => {
    setAmountsHidden(true);
    useSettingsStore.setState((s) => ({ privacy: { ...s.privacy, hide_amounts: true } }));
  });
  fireEvent.click(screen.getByRole('radio', { name: '6M' }));
  await waitFor(() => {
    expect(screen.queryByText(/your average cost/)).toBeNull();
  });
});
