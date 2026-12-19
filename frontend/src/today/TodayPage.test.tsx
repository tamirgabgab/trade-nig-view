import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { emptyToday, renderWithQuery, stubApi } from '../test/render.tsx';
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
          action: 'entry',
          side: 1,
          symbol: 'MSFT',
          price: 410.5,
        },
      ],
    },
  ],
  movers: [{ symbol: 'NVDA', last: 120, change: 6, change_pct: 5.26, time: 1_797_080_000 }],
  portfolio: {
    added: [],
    holdings: [
      {
        account_id: 1,
        symbol: 'VOO',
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
  expect(screen.getByRole('group', { name: 'Journal · 0' })).toHaveTextContent('Nothing new.');
  expect(screen.getByRole('group', { name: 'Portfolio · 1' })).toHaveTextContent('VOO');
  expect(asked).toEqual(['']);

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

test('Mark all as seen moves the boundary to the response time, and asks from it', async () => {
  renderWithQuery(<TodayPage className={undefined} />);
  await userEvent.click(await screen.findByRole('button', { name: 'Mark all as seen' }));
  expect(useSettingsStore.getState().general.todaySeen).toBe(DAY.now);
  await waitFor(() => {
    expect(asked).toContain(`?since=${String(DAY.now)}`);
  });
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
