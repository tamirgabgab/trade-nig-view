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

test('a holding with no day’s move says what is missing, not two dashes', async () => {
  const held = { ...DAY.portfolio.holdings[0], symbol: 'DOWN', chart_symbol: 'DOWN' };
  const holdings = [...DAY.portfolio.holdings, { ...held, change_pct: null, value_change: null }];
  stubApi({ '/api/today': { body: { ...DAY, portfolio: { ...DAY.portfolio, holdings } } } });
  renderWithQuery(<TodayPage className={undefined} />);
  expect(await screen.findByRole('button', { name: /^DOWN/ })).toHaveTextContent(
    /^DOWNToo few bars for a day’s move$/,
  );
  expect(screen.getByRole('button', { name: /^VOO/ })).toHaveTextContent('−1.00%');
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
        total: { value: 49_750, closes_to: '2026-12-23', day: change(-250, 50_000) },
        accounts: { 1: {}, 2: {}, 3: {} },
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
  const line = await within(card).findByRole('button', { name: /moved it most/ });
  expect(line).toHaveTextContent(
    '23/12/2026: −₪250.00 (−0.50%), AAPL moved it most: −₪180.00 (−9.00%)',
  );
  expect(within(card).getByText('₪49,750.00')).toBeInTheDocument();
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

test('an empty day keeps the cards of what is, each with where to start, and folds the rest', async () => {
  stubApi({
    '/api/ledger/overview': { body: { total: { value: 0 }, accounts: {}, holdings: [] } },
    '/api/ledger/goals': { body: { goals: [] } },
  });
  renderWithQuery(<TodayPage className={undefined} />);
  expect(await screen.findByText(/^Nothing new in:/)).toHaveTextContent(
    'Nothing new in: What fired, Paper accounts, Journal, Calendar, Proposals, Data problems, Movers',
  );
  expect(screen.getByText(/^Nothing until 26\/12\/2026/)).toBeInTheDocument();
  await userEvent.click(await screen.findByRole('button', { name: 'Add a goal' }));
  expect(useUiStore.getState()).toMatchObject({
    view: 'portfolio',
    pageTabs: { portfolio: 'goals' },
  });
  useUiStore.getState().setView('today');
  await userEvent.click(await screen.findByRole('button', { name: 'Add an account' }));
  expect(useUiStore.getState().view).toBe('portfolio');
});

describe('Today as a home page (DH6)', () => {
  const layout = () => useSettingsStore.getState().general.today;

  test('Customize hides, shows and orders the cards, and Reset puts them back', async () => {
    renderWithQuery(<TodayPage className={undefined} />);
    await screen.findByRole('group', { name: 'What fired · 1' });
    await userEvent.click(screen.getByRole('button', { name: 'Customize' }));
    const dialog = screen.getByRole('dialog', { name: 'Customize Today' });
    const box = (name: string) => within(dialog).getByRole('checkbox', { name });
    expect(within(dialog).getAllByRole('checkbox')).toHaveLength(10);
    for (const end of ['Move Portfolio up', 'Move Movers down']) {
      expect(within(dialog).getByRole('button', { name: end })).toHaveAttribute(
        'aria-disabled',
        'true',
      );
    }

    // The keys do it all: the ticked box, then the arrows' buttons.
    box('Goals').focus();
    await userEvent.keyboard(' ');
    expect(layout().hidden).toEqual(['goals']);
    const up = within(dialog).getByRole('button', { name: 'Move What fired up' });
    up.focus();
    await userEvent.keyboard('{Enter}');
    expect(up).toHaveFocus(); // its row moved, and the next press moves it again
    await userEvent.keyboard('{Enter}{Enter}');
    expect(layout().order.slice(0, 4)).toEqual(['fired', 'portfolio', 'upcoming', 'goals']);
    // At the top the arrow keeps the focus, so Esc still reaches the dialog.
    await userEvent.keyboard('{Enter}');
    expect(up).toHaveFocus();
    expect(layout().order[0]).toBe('fired');
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
    const cards = screen.getAllByRole('group');
    const names = [
      'What fired · 1',
      'Portfolio · 1',
      'Coming up',
      'Paper accounts · 1',
      'Movers · 1',
    ];
    expect(cards).toHaveLength(names.length);
    names.forEach((name, k) => {
      expect(cards[k]).toHaveAccessibleName(name);
    });

    await userEvent.click(screen.getByRole('button', { name: 'Customize' }));
    await userEvent.click(screen.getByRole('button', { name: 'Reset the cards' }));
    expect(layout()).toEqual(useSettingsStore.getInitialState().general.today);
  });

  test('with every card hidden it says so, and a data problem still has its line', async () => {
    const { general, set } = useSettingsStore.getState();
    set({ general: { ...general, today: { ...general.today, hidden: [...general.today.order] } } });
    const problems = [
      { kind: 'backup', symbol: null, text: 'The backup failed', created: 1_797_050_000 },
      { kind: 'backfill', symbol: 'AAPL', text: '1D: HTTP 503', created: null },
    ];
    stubApi({ '/api/today': { body: { ...DAY, problems } } });
    renderWithQuery(<TodayPage className={undefined} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Choose the cards' }));
    expect(screen.getByRole('dialog', { name: 'Customize Today' })).toBeInTheDocument();
    expect(screen.queryAllByRole('group')).toEqual([]);
    expect(
      screen.getByRole('button', { name: '2 data problems: The backup failed' }),
    ).toBeInTheDocument();
    // The card back: its rows say it, and the line goes.
    await userEvent.click(screen.getByRole('checkbox', { name: 'Data problems' }));
    expect(screen.getByRole('group', { name: 'Data problems · 2' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^2 data problems/ })).toBeNull();
  });

  test('Coming up lists the nearest, how many more there are and what is not read or known', async () => {
    const day = (n: number) => `2026-12-${String(12 + n)}`;
    const event = (n: number, symbol: string | null = null) => ({
      date: day(n),
      kind: symbol === null ? 'us_macro' : 'earnings',
      title: `Release ${String(n)}`,
      time: '08:30',
      source: symbol === null ? 'bls' : 'yahoo',
      symbol,
      when: null,
    });
    const events = [event(0), event(1, 'AAPL'), ...[2, 3, 4, 5, 6, 7, 8, 9].map((n) => event(n))];
    stubApi({
      '/api/today': {
        body: {
          ...emptyToday(),
          calendar: [event(0), event(1, 'TSLA')],
          upcoming: {
            events,
            pending: ['BTC-USD'],
            not_covered: ['HFUND'],
            known: { us_macro: { start: '2026-12-01', end: '2026-12-20' } },
            start: day(0),
            end: day(14),
          },
        },
      },
    });
    renderWithQuery(<TodayPage className={undefined} />);
    const card = await screen.findByRole('group', { name: 'Coming up · 10' });
    expect(within(card).getAllByRole('listitem')).toHaveLength(8);
    const rest = within(card).getByRole('button', { name: 'Show 2 more' });
    expect(card).toHaveTextContent('Show 2 more until 26/12/2026');
    expect(card).toHaveTextContent('No dates are read for HFUND.');
    expect(card).toHaveTextContent('Still reading the dates of BTC-USD.');
    expect(card).toHaveTextContent('US macro: known from 01/12/2026 to 20/12/2026');
    // An event is on the page once: the Calendar card keeps the watchlists' other ones.
    const calendar = screen.getByRole('group', { name: 'Calendar · 1' });
    expect(calendar).toHaveTextContent('TSLA earnings');
    await userEvent.click(rest);
    expect(within(card).getAllByRole('listitem')).toHaveLength(10);
    await userEvent.click(within(card).getByRole('button', { name: /AAPL earnings/ }));
    expect(useChartStore.getState().symbol).toBe('AAPL');
  });

  test('the goals are read again on a page left open', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'setTimeout', 'clearTimeout'] });
    onTestFinished(() => {
      vi.useRealTimers();
    });
    let reads = 0;
    stubApi({
      '/api/today': { body: emptyToday() },
      '/api/ledger/goals': () => {
        reads += 1;
        return Promise.resolve(Response.json({ goals: [] }));
      },
    });
    renderWithQuery(<TodayPage className={undefined} />);
    await act(() => vi.advanceTimersByTimeAsync(1_000));
    expect(reads).toBe(1);
    await act(() => vi.advanceTimersByTimeAsync(10 * 60_000));
    expect(reads).toBe(2);
  });

  test('a goal says its odds by history, or why there are none', async () => {
    const goal = (over: object) => ({
      name: 'House',
      day: '2030-06-01',
      amount: 1_200_000,
      value: 300_000,
      outlook: { months: 41, history: { reached: 0.72 } },
      reason: null,
      ...over,
    });
    stubApi({
      '/api/today': { body: emptyToday() },
      '/api/ledger/goals': {
        body: {
          goals: [
            goal({ id: 1 }),
            goal({ id: 2, name: 'Car', outlook: { months: 0, history: { reached: 1 } } }),
            goal({ id: 3, name: 'Trip', outlook: null, reason: 'Its day passed on 2026-01-01' }),
          ],
        },
      },
    });
    renderWithQuery(<TodayPage className={undefined} />);
    const house = await screen.findByRole('button', { name: /^House/ });
    expect(house).toHaveTextContent(
      'House₪300,000.00 of ₪1,200,000.00by 01/06/2030, 41 months left72.00%',
    );
    expect(screen.getByRole('button', { name: /^Car/ })).toHaveTextContent('under a month left');
    const trip = screen.getByRole('button', { name: /^Trip/ });
    expect(trip).toHaveTextContent('Not computed: Its day passed on 01/01/2026');
    expect(trip).not.toHaveTextContent('%');
  });

  test('the portfolio’s chart: value first, growth beside the benchmark, and the choice is kept', async () => {
    // 1 December and 1 November are before the year and the month back from 11 December.
    // A deposit typed ahead takes the days to February: they have not come.
    vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-12-11T12:00:00') });
    onTestFinished(() => {
      vi.useRealTimers();
    });
    const days = [
      '2025-12-01',
      '2025-12-15',
      '2026-11-01',
      '2026-11-25',
      '2026-12-11',
      '2027-02-28',
    ];
    stubApi({
      '/api/today': { body: emptyToday() },
      '/api/ledger/overview': {
        body: { total: { value: 1500, closes_to: null }, accounts: { 1: {} }, holdings: [] },
      },
      '/api/ledger/performance': {
        body: {
          days,
          value: [1000, 1100, 1150, 1200, 1500, 9500],
          invested: [1000, 1000, 1000, 1000, 1000, 9000],
          growth: [1, 1.1, 1.15, 1.2, 1.5, 1.5],
          benchmark: 'S&P 500 TR',
          benchmark_growth: [1, 1.05, 1.1, 1.25, 1.3, 1.3],
        },
      },
    });
    renderWithQuery(<TodayPage className={undefined} />);
    const card = await screen.findByRole('group', { name: 'Portfolio' });
    expect(await within(card).findByText(/counts a transaction typed ahead/)).toBeInTheDocument();
    // The last year by default, in shekels, against what was put in.
    const chart = () => within(card).getByRole('img');
    await within(card).findByRole('img');
    expect(chart()).toHaveAccessibleName(
      'Equity from 15/12/2025 to 11/12/2026: Value (ILS) ended at 1,500.00, Put in at 1,000.00',
    );
    await userEvent.click(within(card).getByRole('radio', { name: 'Growth' }));
    await userEvent.click(within(card).getByRole('radio', { name: '1M' }));
    // From 100 on the first day shown; all of it is the Performance tab's own.
    expect(chart()).toHaveAccessibleName(
      'Equity from 25/11/2026 to 11/12/2026: Portfolio ended at 125.00, S&P 500 TR at 104.00',
    );
    await userEvent.click(within(card).getByRole('radio', { name: 'All' }));
    expect(chart()).toHaveAccessibleName(
      'Equity from 01/12/2025 to 11/12/2026: Portfolio ended at 150.00, S&P 500 TR at 130.00',
    );
    expect(layout()).toMatchObject({ chart: 'growth', span: 'All' });
  });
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

test('five transactions typed one by one are listed, and the older open from one line (DP1)', async () => {
  const t = { account_id: 1, currency: 'USD', symbol: 'AAPL', units: 1, amount: 50, kind: 'buy' };
  const added = Array.from({ length: 7 }, (_, i) => ({ ...t, id: 9 - i, day: '2026-12-01' }));
  const portfolio = { added, imported: [], holdings: [] };
  stubApi({ '/api/today': { body: { ...emptyToday(), portfolio } } });
  renderWithQuery(<TodayPage className={undefined} />);
  const card = await screen.findByRole('group', { name: 'Portfolio · 7' });
  const rows = () =>
    within(card)
      .getAllByText('Added buy AAPL')
      .filter((row) => row.closest('details')?.open !== false);
  expect(rows()).toHaveLength(5);
  await userEvent.click(within(card).getByText('2 more transactions'));
  expect(rows()).toHaveLength(7);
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
