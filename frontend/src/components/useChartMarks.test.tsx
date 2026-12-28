import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import type { Bar } from '../api/bars.ts';
import { PRIVACY_DEFAULTS } from '../store/privacySettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { stubApi } from '../test/render.tsx';
import { daysUntil, openMark, useChartMarks, type MarkGroup } from './useChartMarks.ts';

const DAYS = ['2026-11-16', '2026-11-17', '2026-11-18', '2026-11-19', '2026-11-20'];
const BARS: Bar[] = DAYS.map((time) => ({
  time,
  open: 100,
  high: 101,
  low: 99,
  close: 100,
  volume: 1,
}));

const event = (date: string, kind: string, over: Record<string, unknown> = {}) => ({
  date,
  kind,
  symbol: kind === 'early_close' ? null : 'AAPL',
  title: kind,
  source: 'alpaca',
  estimated: false,
  unofficial: false,
  ...over,
});

const JOURNAL = {
  entries: [
    {
      id: 'abc123abc123',
      decision: { symbol: 'AAPL', side: 'long', interval: '1D' },
      // A daily decision's fill time is its bar's midnight UTC.
      outcome: {
        code: 'target', both: false, fill_time: Date.parse('2026-11-17T00:00:00Z') / 1000,
        fill_price: 100.5, exit_time: Date.parse('2026-11-19T00:00:00Z') / 1000,
        exit_price: 103, r: 1.2, known_at: 0,
      }, // prettier-ignore
      notes: [],
      void: null,
    },
    {
      id: 'void00000000',
      decision: { symbol: 'AAPL', side: 'long', interval: '1D' },
      outcome: { code: 'stop', both: false, fill_time: 0, fill_price: 1, exit_time: 0,
                 exit_price: 1, r: -1, known_at: 0 }, // prettier-ignore
      notes: [],
      void: { time: 1, text: 'mistake' },
    },
  ],
};

function render(hidden: ReadonlySet<MarkGroup> = new Set(), adjusted = true) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return renderHook(
    () =>
      useChartMarks({
        symbol: 'AAPL',
        interval: '1D',
        bars: BARS,
        adjusted,
        zone: 'America/New_York',
        hidden,
        enabled: true,
      }),
    { wrapper },
  );
}

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  stubApi({
    '/api/calendar': {
      body: {
        events: [
          event('2026-11-17', 'dividend'),
          event('2026-11-18', 'earnings', { when: 'after_close' }),
          event('2026-11-21', 'split'), // Saturday: no bar
          event('2026-11-27', 'early_close', { time: '13:00' }),
          event('2026-12-03', 'earnings'),
        ],
        pending: [],
      },
    },
    '/api/journal': { body: JOURNAL },
    '/api/accounts/fills': {
      body: [
        { account: 'acc-1', name: 'A', seq: 7, action: 'entry', time: Date.parse('2026-11-16T00:00:00Z') / 1000,
          interval: '1D', price: 99, side: 1, strategy: 's', win: null }, // prettier-ignore
      ],
    },
  });
});

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date('2026-11-20T15:00:00Z')); // Friday, in New York and in Israel
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("marks the calendar's events and the journal's trades on the bars that hold them", async () => {
  const { result } = render();
  await waitFor(() => {
    expect(result.current.marks.length).toBe(4);
  });
  const marks = result.current.marks.map((m) => [m.id, m.index, m.text ?? m.shape]);
  expect(marks).toEqual([
    ['event:dividend:AAPL:2026-11-17', 1, 'D'],
    ['event:earnings:AAPL:2026-11-18', 2, 'E'],
    ['journal:abc123abc123:fill', 1, 'arrowUp'], // its own day, not the day before in New York
    ['journal:abc123abc123:exit', 3, 'square'],
  ]);
  // The first event past the last bar: the chip's (the split's Saturday is before it).
  expect(result.current.next?.date).toBe('2026-11-21');
});

it("counts the chip's days from the exchange's day, not the display's (LP11)", async () => {
  // 03:00 UTC on Saturday the 21st: still Friday 22:00 in New York, already Saturday in Israel.
  vi.setSystemTime(new Date('2026-11-21T03:00:00Z'));
  const { result } = render();
  await waitFor(() => {
    expect(result.current.next?.date).toBe('2026-11-21');
  });
  expect(result.current.today).toBe('2026-11-20'); // the split is tomorrow, not today
});

it("draws the paper accounts' only with their toggle, and nothing of a hidden group", async () => {
  useSettingsStore.setState((s) => ({
    chart: { ...s.chart, marks: { ...s.chart.marks, paper: true } },
  }));
  const { result } = render(new Set<MarkGroup>(['events']));
  await waitFor(() => {
    expect(result.current.marks.some((m) => m.id === 'paper:acc-1:7')).toBe(true);
  });
  expect(result.current.marks.some((m) => m.id.startsWith('event:'))).toBe(false);
  expect(result.current.next).toBeNull();
});

it('a click opens the row a marker names', () => {
  openMark('journal:abc123abc123:fill');
  expect(useUiStore.getState().rowGo).toMatchObject({ place: 'journal', id: 'abc123abc123' });
  expect(useUiStore.getState().sidebarTab).toBe('tradeplan');
  openMark('paper:acc-1:7');
  expect(useUiStore.getState().rowGo).toMatchObject({ place: 'account', id: 'acc-1', row: 7 });
  expect(useUiStore.getState().view).toBe('agents');
  openMark('event:earnings:AAPL:2026-12-03');
  expect(useUiStore.getState().rowGo).toMatchObject({ place: 'calendar', id: '2026-12' });
  expect(useUiStore.getState().view).toBe('calendar');
});

it('counts the days to an event', () => {
  expect(daysUntil('2026-11-25', '2026-11-20')).toBe(5);
  expect(daysUntil('2027-03-15', '2027-03-14')).toBe(1); // across the US clock change
});

it("draws each real account's buys and sells and its cost line, but not a hidden account's (XY16)", async () => {
  const account = (id: number, name: string, cost: number | null) => ({
    account_id: id,
    name,
    trades: [
      { day: '2026-11-17', side: 'buy', units: 5, price: 99.5 },
      { day: '2026-11-19', side: 'sell', units: 2, price: 101 },
    ],
    average_cost: cost,
  });
  stubApi({
    '/api/ledger/chart': {
      body: {
        symbol: 'AAPL',
        currency: 'USD',
        accounts: [account(1, 'Leumi', 99.5), account(2, 'IBI', 98), account(3, 'Old', null)],
      },
    },
  });
  useSettingsStore.setState((s) => ({
    chart: { ...s.chart, marks: { ...s.chart.marks, ledgerOff: [2] } },
  }));
  const { result } = render();
  await waitFor(() => {
    expect(result.current.marks.filter((m) => m.id.startsWith('real:'))).toHaveLength(4);
  });
  const real = result.current.marks.filter((m) => m.id.startsWith('real:'));
  expect(real.map((m) => [m.id, m.index, m.shape, m.tone, m.price])).toEqual([
    ['real:1:0', 1, 'arrowUp', 'up', 99.5],
    ['real:1:1', 3, 'arrowDown', 'down', 101],
    ['real:3:0', 1, 'arrowUp', 'up', 99.5],
    ['real:3:1', 3, 'arrowDown', 'down', 101],
  ]);
  expect(result.current.costs).toEqual([{ price: 99.5, title: 'Leumi cost' }]);
  // The axis would say what Hide amounts hides in Holdings (QW7).
  act(() => {
    useSettingsStore.getState().set({ privacy: { ...PRIVACY_DEFAULTS, hide_amounts: true } });
  });
  expect(result.current.costs).toEqual([]);
});

it('draws no real trade with the switch off or the group hidden (XY16)', async () => {
  stubApi({
    '/api/ledger/chart': {
      body: { symbol: 'AAPL', currency: 'USD', accounts: [
        { account_id: 1, name: 'A', trades: [{ day: '2026-11-17', side: 'buy', units: 1, price: 1 }],
          average_cost: 1 },
      ] }, // prettier-ignore
    },
  });
  const { result } = render(new Set<MarkGroup>(['real']));
  await new Promise((settled) => setTimeout(settled, 50)); // any read had its time
  expect(result.current.marks.some((m) => m.id.startsWith('real:'))).toBe(false);
  expect(result.current.costs).toEqual([]);
});

it('asks for the real trades in the bars’ own terms, adjusted or not (XY16)', async () => {
  const asked: (string | null)[] = [];
  stubApi({
    '/api/ledger/chart': (url) => {
      asked.push(url.searchParams.get('adjusted'));
      return Promise.resolve(Response.json({ symbol: 'AAPL', currency: 'USD', accounts: [] }));
    },
  });
  render(new Set(), false);
  render();
  await waitFor(() => {
    expect(asked.sort()).toEqual(['false', 'true']);
  });
});
