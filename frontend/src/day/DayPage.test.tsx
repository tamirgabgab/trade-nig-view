import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Day, LedgerDay } from '../api/day.ts';
import { localToday } from '../components/lessonsView.ts';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { closeExplain, useExplainStore } from '../store/explainStore.ts';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { DayPage } from './DayPage.tsx';

const at = (iso: string) => Date.parse(iso) / 1000;

const DAY: Day = {
  day: '2026-11-19',
  previous: '2026-11-18',
  next: '2026-11-20',
  markets: [
    { name: 'New York', open: true },
    { name: 'Tel Aviv', open: false },
  ],
  indexes: [{ symbol: 'SPY', change_pct: 0.5 }],
  movers: [{ symbol: 'NVDA', change_pct: -5.26 }],
  watched: 12,
  with_bar: 11,
  fired: [
    {
      id: 1,
      created: at('2026-11-19T18:00:00Z'),
      kind: 'alert',
      title: 'AAPL crossed 200',
      body: '',
      link: { symbol: 'AAPL', view: null, tab: null, settings: null },
      read: false,
    },
  ],
  kept_from: at('2026-10-01T10:00:00Z'),
  decisions: [
    {
      id: 'd1',
      symbol: 'AAPL',
      side: 'long',
      entered: true,
      confidence: 60,
      note: 'the gap held',
      added: ['added at the close'],
      void: null,
    },
  ],
  closed: [
    {
      id: 'd0',
      symbol: 'MSFT',
      side: 'short',
      code: 'stop',
      r: -1,
      known_at: at('2026-11-19T21:00:00Z'),
    },
  ],
  later: [
    {
      id: 'd1',
      symbol: 'AAPL',
      day: '2026-11-24',
      kind: 'outcome',
      code: 'target',
      r: 2,
      text: '',
    },
    {
      id: 'd1',
      symbol: 'AAPL',
      day: '2026-11-25',
      kind: 'note',
      code: null,
      r: null,
      text: 'too early',
    },
  ],
  accounts: [
    {
      id: 'acc',
      name: 'Swing',
      fills: [
        {
          seq: 7,
          time: at('2026-11-19'),
          interval: '1D',
          action: 'entry',
          side: 1,
          symbol: 'MSFT',
          price: 410.5,
        },
      ],
    },
    {
      id: 'trend',
      name: 'Trend',
      fills: [
        {
          seq: 9,
          time: at('2026-11-19'),
          interval: '1D',
          action: 'exit',
          side: 1,
          symbol: 'IEF',
          price: 95,
          part: true,
        },
      ],
    },
  ],
  calendar: [],
  calendar_known: { us_macro: { start: '2027-01-01', end: '2027-12-31' } },
  headlines: [
    {
      id: 5,
      time: at('2026-11-19T14:00:00Z'),
      headline: 'Apple does a thing',
      source: 'benzinga',
      url: 'https://example.com/5',
      symbols: ['AAPL'],
    },
  ],
  no_headlines: ['VOO'],
} as unknown as Day;

const LEDGER = {
  day: '2026-11-19',
  currency: 'ILS',
  since: '2025-06-02',
  value: 10_000,
  put_in: 500,
  made: 190,
  ret: 0.02,
  balance: false,
  causes: [
    { kind: 'holding', name: 'AAPL', account_id: null, amount: 250, share: 0.0263, move: 0.03 },
    { kind: 'dollar', name: '', account_id: null, amount: -60, share: -0.0063, move: null },
  ],
  transactions: [
    { id: 3, account_id: 1, day: '2026-11-19', kind: 'buy', currency: 'USD', symbol: 'AAPL',
      units: 2, amount: 400 },
  ],
  warnings: [],
} as unknown as LedgerDay; // prettier-ignore

const ACCOUNTS = [
  { id: 1, name: 'Broker', currency: 'USD', kind: 'brokerage' },
  { id: 2, name: 'Fund', currency: 'ILS', kind: 'study_fund' },
];

let asked: string[] = [];
let served: { day: Partial<Day>; ledger: Partial<LedgerDay> };

const show = (pageTabs: { day?: string } = { day: '2026-11-19' }) => {
  useUiStore.setState({ view: 'day', pageTabs });
  return renderWithQuery(<DayPage className={undefined} />);
};
const card = (name: string | RegExp) => screen.findByRole('group', { name });

beforeEach(() => {
  asked = [];
  served = { day: {}, ledger: {} };
  useUiStore.setState(useUiStore.getInitialState());
  stubApi({
    '/api/day': (url) => {
      asked.push(`day${url.search}`);
      const day = url.searchParams.get('day') ?? '';
      return Promise.resolve(Response.json({ ...DAY, day, ...served.day }));
    },
    '/api/ledger/day': (url) => {
      asked.push(`ledger${url.search}`);
      return Promise.resolve(Response.json({ ...LEDGER, ...served.ledger }));
    },
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/journal/days': { body: { days: [] } },
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  setAmountsHidden(false);
});

test('the portfolio first, then each part in its place, what came later folded last', async () => {
  show();
  await card('What moved it');
  await card('The market');
  expect(await card('Your portfolio')).toHaveTextContent('+₪190.00 (+2.00%)');
  const heads = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent);
  expect(heads).toEqual([
    'Thu 19/11/2026',
    'Your portfolio',
    'What moved it',
    'The market',
    'What fired · 1',
    'What you did · 3',
    'Events and headlines',
    'Your note',
  ]);
  expect(await card('Your portfolio')).toHaveTextContent(
    'Worth ₪10,000.00 at its end. You put in ₪500.00, not counted as a gain.',
  );
  const moved = screen.getByRole('table', { name: 'What moved it' });
  const rows = [...moved.querySelectorAll('tr')].map((r) =>
    [...r.children].map((c) => c.textContent),
  );
  expect(rows).toEqual([
    ['From', 'Its close', 'Made', 'Of the day'],
    ['AAPL', '+3.00%', '+₪250.00', '+2.63%'],
    ['The dollar’s move', '', '−₪60.00', '−0.63%'],
    ['The day', '', '+₪190.00', '+2.00%'],
  ]);
  expect(await card('The market')).toHaveTextContent('New York was open, Tel Aviv was closed.');
  expect(await card('The market')).toHaveTextContent('11 of 12 have a close of this day');

  // The decision stands as it was recorded: how it ended is not beside it, only in the fold.
  const did = await card('What you did · 3');
  expect(did).toHaveTextContent('Decision: AAPL long');
  expect(did).toHaveTextContent('the gap held');
  expect(did).toHaveTextContent('added at the close');
  expect(did).toHaveTextContent('Ended: MSFT short, Stop');
  expect(did).not.toHaveTextContent('Target');
  const folds = screen.getAllByRole('group').filter((g) => g.tagName === 'DETAILS');
  expect(folds.map((f) => f.querySelector('summary')?.textContent)).toEqual([
    'Paper accounts’ trades · 2',
    'Known later · 2',
  ]);
  expect(folds.every((f) => !(f as HTMLDetailsElement).open)).toBe(true);
  expect(folds[0]).toHaveTextContent('Swing: Entry MSFT');
  expect(folds[0]).toHaveTextContent('Trend: Sell IEF'); // a part of a position, not an exit (BT6)
  expect(folds[1]).toHaveTextContent('24/11/2026AAPL, Target+2.00R');
  expect(folds[1]).toHaveTextContent('25/11/2026AAPL, Note: too early');

  const events = await card('Events and headlines');
  expect(events).toHaveTextContent('Not downloaded for this day: VOO.');
  expect(events).toHaveTextContent('US macro: known from 01/01/2027 to 31/12/2027.');
  expect(within(events).getByRole('link', { name: 'Apple does a thing' })).toHaveAttribute(
    'rel',
    'noopener noreferrer',
  );
});

test('the arrows go to the nearest day with something, and stay at the end', async () => {
  const user = userEvent.setup();
  show();
  await card('The market');
  served.day = { previous: '2026-11-17', next: null };
  await user.click(screen.getByRole('button', { name: 'Previous day' }));
  expect(useUiStore.getState().pageTabs.day).toBe('2026-11-18');
  await waitFor(() => {
    expect(asked).toContain('day?day=2026-11-18');
  });
  const next = screen.getByRole('button', { name: 'Next day' });
  await waitFor(() => {
    expect(next).toHaveAttribute('aria-disabled', 'true');
  });
  await user.click(next);
  expect(useUiStore.getState().pageTabs.day).toBe('2026-11-18');
  expect(next).toHaveFocus();
});

test('it shows the Portfolio’s account and currency, and changes them for both', async () => {
  const user = userEvent.setup();
  usePortfolioScope.setState({ account: 2, currency: 'USD' });
  show();
  await waitFor(() => {
    expect(asked).toContain('ledger?day=2026-11-19&currency=USD&account_id=2');
  });
  expect(await screen.findByRole('combobox', { name: 'Account' })).toHaveValue('2');
  await user.selectOptions(screen.getByRole('combobox', { name: 'Account' }), 'All accounts');
  await user.click(screen.getByRole('radio', { name: 'ILS' }));
  expect(usePortfolioScope.getState()).toMatchObject({ account: null, currency: 'ILS' });
  await waitFor(() => {
    expect(asked).toContain('ledger?day=2026-11-19&currency=ILS');
  });
});

test('an old day says "Not kept", a quiet one that nothing fired', async () => {
  served.day = { fired: [], kept_from: at('2026-12-01T10:00:00Z') };
  show();
  expect(await card('What fired')).toHaveTextContent(
    'Not kept: the notification centre begins on 01/12/2026.',
  );
});

test('a quiet day that is kept, no portfolio yet, and a weekend', async () => {
  served.day = {
    fired: [],
    decisions: [],
    closed: [],
    markets: DAY.markets.map((m) => ({ ...m, open: false })),
  };
  served.ledger = { since: null, value: null, causes: [], transactions: [] };
  show();
  expect(await card('What fired')).toHaveTextContent('Nothing fired.');
  expect(await card('What you did')).toHaveTextContent(
    'No transaction of the accounts shown, and no decision.',
  );
  await waitFor(() => {
    expect(screen.getByRole('group', { name: 'Your portfolio' })).toHaveTextContent(
      'No transactions here yet.',
    );
  });
  expect(screen.queryByRole('group', { name: 'What moved it' })).toBeNull();
  expect(await card('Events and headlines')).toHaveTextContent('New York had no session');
});

test('a note says when it was written only if that was later', async () => {
  let updated = '2026-11-19T20:00:00Z';
  const saved = () => ({ day: '2026-11-19', text: 'Mine', revision: 1, updated_at: updated });
  stubApi({
    '/api/day': { body: DAY },
    '/api/ledger/day': { body: LEDGER },
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/journal/days': () => Promise.resolve(Response.json({ days: [saved()] })),
  });
  const first = show();
  expect(await screen.findByDisplayValue('Mine')).toBeInTheDocument();
  expect(screen.queryByText(/^Last written/)).toBeNull();
  first.unmount();
  updated = '2026-11-23T20:00:00Z';
  show();
  expect(await screen.findByText('Last written on 23/11/2026.')).toBeInTheDocument();
});

test('transactions that are not read are not said to be none', async () => {
  let answer: (got: Response) => void = () => undefined;
  served.day = { decisions: [], closed: [] };
  stubApi({
    '/api/day': { body: { ...DAY, ...served.day } },
    '/api/ledger/day': () =>
      new Promise((resolve) => {
        answer = resolve;
      }),
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/journal/days': { body: { days: [] } },
  });
  show();
  const did = await card('What you did');
  expect(did).not.toHaveTextContent('No transaction');
  answer(Response.json({ title: 'Broken', status: 500 }, { status: 500 }));
  await waitFor(() => {
    expect(did).toHaveTextContent('The transactions could not be read.');
  });
  expect(did).not.toHaveTextContent('No transaction');
});

test('the result and its percent say where they come from (WV9)', async () => {
  const money = (label: string, value: number) =>
    ({ label, value, kind: 'money', currency: 'ILS', source: 'Your ledger' }) as const;
  const made = {
    ...money('What the day made', 190),
    how: 'difference' as const,
    parts: [
      money('Worth at its end', 10_000),
      money('Worth the day before', 9_310),
      money('Money in', 500),
    ],
  };
  served.ledger = {
    made_of: made as unknown as NonNullable<LedgerDay['made_of']>,
    ret_of: {
      ...made,
      label: 'The day’s return',
      kind: 'percent',
    } as unknown as NonNullable<LedgerDay['ret_of']>,
  };
  show();
  await card('What moved it');
  const [amount, share] = [...(await card('Your portfolio')).querySelectorAll('[data-explained]')];
  expect(amount).toHaveTextContent('+₪190.00');
  expect(share).toHaveTextContent('+2.00%');
  expect(amount?.closest('[data-dir]')).toBe(share?.closest('[data-dir]')); // one coloured number
  fireEvent.click(amount as HTMLElement, { altKey: true });
  expect(useExplainStore.getState().shown).toMatchObject({
    value: 190,
    of: { label: 'What the day made', signed: true },
  });
  closeExplain();
});

test('with no day in the address it is today, so far', async () => {
  show({});
  expect(await screen.findByRole('heading', { name: /· so far$/ })).toBeInTheDocument();
  expect(asked[0]).toContain(localToday());
});

test('hidden amounts leave the percents, and a mover opens the chart at the day', async () => {
  const user = userEvent.setup();
  setAmountsHidden(true);
  show();
  const mine = await card('What moved it');
  expect(mine).toHaveTextContent('+2.63%');
  await card('The market');
  for (const name of ['Your portfolio', 'What moved it', /^What you did/]) {
    expect(await card(name)).not.toHaveTextContent(/[₪$][\d,]/);
  }
  await user.click(screen.getByRole('button', { name: /^NVDA/ }));
  expect(useChartStore.getState().symbol).toBe('NVDA');
  expect(useChartDataStore.getState().focus?.time).toBe('2026-11-19');
  expect(useUiStore.getState().view).toBe('chart');
});
