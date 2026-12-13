import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import type { Bar } from '../api/bars.ts';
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

function render(hidden: ReadonlySet<MarkGroup> = new Set()) {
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
