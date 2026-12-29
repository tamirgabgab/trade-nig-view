import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { emptyToday, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { TodayPage } from './TodayPage.tsx';

const DAY = {
  ...emptyToday(),
  fired: [
    {
      id: 1,
      created: 1_797_050_000,
      kind: 'alert',
      title: 'AAPL crossed 200',
      body: '',
      link: { symbol: 'AAPL' },
      read: false,
    },
  ],
  accounts: [
    {
      id: 'acc',
      name: 'Swing',
      status: 'live',
      equity: 101_000,
      change_pct: 1.5,
      fills: [
        {
          seq: 7,
          time: 1_797_040_000,
          interval: '1h',
          action: 'entry',
          side: 1,
          symbol: 'MSFT',
          price: 410.5,
          part: false,
        },
        {
          seq: 8,
          time: 1_797_040_000,
          interval: '1h',
          action: 'exit',
          side: 1,
          symbol: 'IEF',
          price: 95.5,
          part: true,
        },
      ],
    },
  ],
  movers: [
    { symbol: 'NVDA', last: 120, change: 6, change_pct: 5.26, time: 1_797_080_000, spark: [] },
  ],
  portfolio: {
    added: [],
    imported: [],
    holdings: [
      {
        account_id: 1,
        symbol: 'VOO',
        chart_symbol: 'VOO',
        currency: 'USD',
        units: 3,
        change_pct: -1,
        value_change: -15,
      },
    ],
  },
};

let asked: string[] = [];

beforeEach(() => {
  asked = [];
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  stubApi({
    '/api/today': (url) => {
      asked.push(url.search);
      return Promise.resolve(Response.json(DAY));
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

test('shows each block with its rows and goes where an item lives', async () => {
  renderWithQuery(<TodayPage className={undefined} />);
  expect(await screen.findByRole('group', { name: 'What fired · 1' })).toBeInTheDocument();
  expect(screen.getByRole('group', { name: 'Portfolio · 1' })).toHaveTextContent('VOO');
  // The blocks with nothing new: no card, one line after the rest, each name opening its place.
  expect(screen.queryByRole('group', { name: /^Journal/ })).toBeNull();
  const quiet = screen.getByText(/^Nothing new in:/);
  expect(quiet).toHaveTextContent('Nothing new in: Journal');
  const groups = screen.getAllByRole('group');
  expect(groups.at(-1)?.compareDocumentPosition(quiet)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  await userEvent.click(within(quiet).getByRole('button', { name: 'Journal' }));
  expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'tradeplan' });
  useUiStore.getState().setView('today');
  expect(asked).toEqual(['']);

  // A trend portfolio sells a part: not an exit (BT6).
  expect(screen.getByRole('button', { name: /Sell IEF/ })).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Last session: 11/12/2026' }));
  expect(useUiStore.getState()).toMatchObject({ view: 'day', pageTabs: { day: '2026-12-11' } });

  await userEvent.click(screen.getByRole('button', { name: /Entry MSFT/ }));
  expect(useUiStore.getState().view).toBe('agents');
  expect(useUiStore.getState().rowGo).toMatchObject({ place: 'account', id: 'acc', row: 7 });

  await userEvent.click(screen.getByRole('button', { name: /NVDA/ }));
  expect(useChartStore.getState().symbol).toBe('NVDA');
  expect(useUiStore.getState().view).toBe('chart');

  await userEvent.click(screen.getByRole('button', { name: /AAPL crossed 200/ }));
  expect(useChartStore.getState().symbol).toBe('AAPL');

  // A side panel tab opens on the chart, not under Today.
  useUiStore.getState().setView('today');
  await userEvent.click(screen.getByRole('button', { name: 'Open alerts' }));
  expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'alerts' });
});

test('the portfolio’s last session opens its card, with nothing new too (QW5)', async () => {
  const change = (amount: number, base: number) => ({ amount, base, prices: amount, dollar: 0 });
  const held = (symbol: string, account_id: number, amount: number, weight_pct: number | null) => ({
    symbol,
    account_id,
    day: change(amount, 1000),
    weight_pct,
  });
  stubApi({
    '/api/today': { body: emptyToday() },
    '/api/ledger/overview': {
      body: {
        total: { closes_to: '2026-12-23', day: change(-250, 50_000) },
        accounts: {},
        holdings: [
          held('AAPL', 1, -100, 10),
          held('MSFT', 1, -120, 10),
          held('AAPL', 2, -80, 10),
          held('NVDA', 3, 900, null), // a Model portfolio's
        ],
      },
    },
  });
  renderWithQuery(<TodayPage className={undefined} />);
  const card = await screen.findByRole('group', { name: 'Portfolio' });
  const line = within(card).getByRole('button', { name: /moved it most/ });
  expect(line).toHaveTextContent(
    '23/12/2026: −₪250.00 (−0.50%), AAPL moved it most: −₪180.00 (−9.00%)',
  );
  expect(screen.queryByText(/^Nothing changed/)).toBeNull();
  await userEvent.click(line);
  expect(useUiStore.getState().view).toBe('portfolio');
});

test('a mover shows its short name, its company and its line, and opens its symbol (FL1)', async () => {
  const spx = { last: 6910, change: 80, change_pct: 1.2, time: 1_797_080_000, spark: [1, 2, 3] };
  stubApi({
    '/api/today': { body: { ...DAY, movers: [...DAY.movers, { ...spx, symbol: '^GSPC' }] } },
    '/api/symbols': { body: SYMBOLS },
  });
  renderWithQuery(<TodayPage className={undefined} />);
  const row = await screen.findByRole('button', { name: /^SPX ?S&P 500 Index ?6,910/ });
  expect(row).toHaveAttribute('data-symbol-menu', '^GSPC');
  expect(row).toHaveAttribute('title', 'Open SPX on the chart');
  expect(row.querySelector('polyline')).not.toBeNull();
  // Not in the app's list: its ticker, no company and no line.
  const nvda = screen.getByRole('button', { name: /^NVDA ?120/ });
  expect(nvda.querySelector('svg')).toBeNull();
  // A holding stays as it was typed in the ledger, with the same menu.
  expect(screen.getByRole('button', { name: /^VOO/ })).toHaveAttribute('data-symbol-menu', 'VOO');
  await userEvent.click(row);
  expect(useChartStore.getState().symbol).toBe('^GSPC');
});

test('Mark all as seen moves the boundary to the response time, and asks from it', async () => {
  renderWithQuery(<TodayPage className={undefined} />);
  await userEvent.click(await screen.findByRole('button', { name: 'Mark all as seen' }));
  expect(useSettingsStore.getState().general.todaySeen).toBe(DAY.now);
  await waitFor(() => {
    expect(asked).toContain(`?since=${String(DAY.now)}`);
  });
});

describe('the year-end line (RM2)', () => {
  let lists = 0;
  let marks: { id: string; result: string; note: string; at: number }[] = [];
  const tick = (check: string) => ({
    id: `bank 2026 ${check}`,
    result: 'passed',
    note: '',
    at: 1,
  });
  beforeEach(() => {
    lists = 0;
    marks = ['fee', 'tax', 'day'].map(tick);
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] });
  });
  afterEach(() => {
    vi.useRealTimers();
  });
  const show = async (day: string, days_left: number, lines: unknown[]) => {
    vi.setSystemTime(new Date(`${day}T12:00:00`));
    stubApi({
      '/api/today': { body: DAY },
      '/api/ledger/year-end': () => {
        lists += 1;
        return Promise.resolve(Response.json({ lines, days_left, year: 2026 }));
      },
      '/api/marks': { body: marks },
    });
    renderWithQuery(<TodayPage className={undefined} />);
    await screen.findByRole('group', { name: 'What fired · 1' });
  };

  test.each(['2026-11-30', '2027-01-01'])('not on %s, and nothing is asked', async (day) => {
    await show(day, 31, [{}, {}]);
    expect(screen.queryByText(/lower this year's tax/)).toBeNull();
    expect(lists).toBe(0);
  });

  test('on 1 December it counts the holdings and the days, and opens the list', async () => {
    await show('2026-12-01', 30, [{}, {}, {}]);
    const line = await screen.findByRole('button', { name: /lower this year's tax/ });
    expect(line).toHaveTextContent(
      "3 holdings at a loss would lower this year's tax if sold by 31 December: 30 days left",
    );
    await userEvent.click(line);
    expect(useUiStore.getState()).toMatchObject({
      view: 'portfolio',
      pageTabs: { portfolio: 'income' },
    });
  });

  test('it says how many of the bank checks are left (DC1)', async () => {
    marks = [tick('tax')];
    await show('2026-12-01', 30, [{}]);
    expect(await screen.findByText(/: 30 days left, 2 checks left with your bank$/)).toBeVisible();
  });

  test('31 December is the last day', async () => {
    await show('2026-12-31', 0, [{}]);
    expect(await screen.findByText(/: the last day$/)).toHaveTextContent(/^1 holding at a loss/);
  });

  test('a page left open is asked again when the day turns, and only then', async () => {
    await show('2026-12-30', 1, [{}]);
    expect(await screen.findByText(/: 1 day left$/)).toBeInTheDocument();
    const minute = () => {
      act(() => {
        vi.advanceTimersByTime(60_000);
      });
    };
    minute();
    expect(lists).toBe(1);
    vi.setSystemTime(new Date('2026-12-31T00:00:30'));
    minute();
    // vi's: the page's own waitFor polls with the interval that is faked here.
    await vi.waitFor(() => {
      expect(lists).toBe(2);
    });
    vi.setSystemTime(new Date('2027-01-01T00:00:30'));
    minute();
    expect(screen.queryByText(/lower this year's tax/)).toBeNull();
    expect(lists).toBe(2);
  });

  test('with nothing to save there is no line', async () => {
    await show('2026-12-31', 0, []);
    await waitFor(() => {
      expect(lists).toBe(1);
    });
    expect(screen.queryByText(/lower this year's tax/)).toBeNull();
  });
});

test('a release says its time, as in the calendar (DH3)', async () => {
  const release = {
    date: '2027-01-13',
    kind: 'us_macro',
    title: 'US CPI',
    time: '08:30',
    source: 'bls',
    symbol: null,
  };
  stubApi({ '/api/today': { body: { ...DAY, calendar: [release] } } });
  renderWithQuery(<TodayPage className={undefined} />);
  expect(await screen.findByText('US CPI, 08:30 NY')).toBeInTheDocument();
});

test('an empty day says so', async () => {
  stubApi({});
  renderWithQuery(<TodayPage className={undefined} />);
  expect(await screen.findByText(/Nothing changed in your alerts/)).toBeInTheDocument();
});

test('a slow read shows the skeleton, not a blank page', async () => {
  stubApi({ '/api/today': () => new Promise<Response>(() => undefined) });
  renderWithQuery(<TodayPage className={undefined} />);
  expect(await screen.findByRole('status')).toHaveTextContent('Reading what changed…');
});

describe('the half-year tax report (RM3)', () => {
  const DUE = {
    year: 2026,
    half: 2,
    report_by: '2027-01-31',
    days_left: 30,
    urgent: false,
    sales: 3,
  };
  const show = async (due: object | null) => {
    stubApi({ '/api/today': { body: DAY }, '/api/ledger/advance-due': { body: due } });
    renderWithQuery(<TodayPage className={undefined} />);
    await screen.findByRole('group', { name: 'What fired · 1' });
  };

  test('one line with the sales and the days, no amount, which opens Income & tax', async () => {
    await show(DUE);
    const line = await screen.findByRole('button', { name: /no Israeli tax withheld/ });
    expect(line).toHaveTextContent(
      "If you file a yearly tax return: report July–December 2026's 3 sales with no Israeli tax withheld by 31/01/2027: 30 days left",
    );
    expect(line.className).not.toMatch(/urgent/);
    await userEvent.click(line);
    expect(useUiStore.getState()).toMatchObject({
      view: 'portfolio',
      pageTabs: { portfolio: 'income' },
    });
  });

  test.each([
    [7, '7 days left'],
    [0, 'today'],
    [-2, '2 days late, or mark it as reported'],
  ])('%i days before it is a warning', async (days_left, text) => {
    await show({ ...DUE, days_left, urgent: true });
    const line = await screen.findByRole('button', { name: /no Israeli tax withheld/ });
    expect(line).toHaveTextContent(new RegExp(`: ${text}$`));
    expect(line.className).toMatch(/urgent/);
  });

  test('nothing when no report is near', async () => {
    await show(null);
    expect(screen.queryByText(/no Israeli tax withheld/)).toBeNull();
  });
});

test('the theses that are due a look, by name, open the holdings (RM9)', async () => {
  const due = [
    { symbol: 'AAPL', review: '2026-12-01' },
    { symbol: 'MSFT', review: '2026-12-20' },
  ];
  stubApi({ '/api/today': { body: DAY }, '/api/ledger/reviews': { body: due } });
  renderWithQuery(<TodayPage className={undefined} />);
  await userEvent.click(
    await screen.findByRole('button', { name: /what you wrote .* still hold\? AAPL, MSFT$/ }),
  );
  expect(useUiStore.getState()).toMatchObject({
    view: 'portfolio',
    pageTabs: { portfolio: 'holdings' },
  });
});

test('an import is one line that opens to its transactions, and one of the block’s count (UI2)', async () => {
  const user = userEvent.setup();
  const t = { account_id: 1, currency: 'USD', symbol: 'AAPL', units: 1, amount: 50 };
  stubApi({
    '/api/today': {
      body: {
        ...emptyToday(),
        portfolio: {
          added: [{ ...t, id: 1, day: '2026-12-01', kind: 'sell' }],
          imported: [
            {
              id: 4,
              file_name: 'bank.csv',
              account: 'Bank',
              rows: 84,
              transactions: [
                { ...t, id: 9, day: '2026-11-20', kind: 'buy' },
                { ...t, id: 8, day: '2026-11-19', kind: 'opening_lot' },
              ],
            },
          ],
          holdings: [],
        },
      },
    },
  });
  renderWithQuery(<TodayPage className={undefined} />);
  const card = await screen.findByRole('group', { name: 'Portfolio · 2' });
  expect(within(card).getByRole('button', { name: /^Added sell AAPL/ })).toBeVisible();
  const line = within(card).getByText('Imported 84 transactions');
  expect(line.closest('summary')).toHaveTextContent('bank.csv, Bank');
  expect(within(card).getByText(/^Added buy/)).not.toBeVisible();
  await user.click(line);
  expect(within(card).getByText(/^Added buy/)).toBeVisible();
  expect(within(card).getByText(/^Added opening lot/)).toBeVisible();
  expect(within(card).getByText('The newest 2; the portfolio has them all.')).toBeVisible();
});
