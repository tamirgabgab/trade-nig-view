import { focusManager, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render } from '@testing-library/react';
import type { ReactNode } from 'react';

import { RunStatus } from '../components/RunStatus.tsx';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { alertsBody } from '../test/alertsBody.ts';
import { stubApi } from '../test/render.tsx';
import { useAccountNotes } from './accounts.ts';
import { useAlerts } from './alerts.ts';
import { useInbox } from './inbox.ts';
import { useShownQuotes, useSymbolQuote } from './market.ts';

/** What a hidden window goes on asking (FL1): what it has to tell, and the title's price. */
function Asks() {
  useInbox();
  useAlerts();
  useAccountNotes();
  useSymbolQuote('AAPL', true);
  useShownQuotes();
  return <RunStatus short={false} />;
}

afterEach(() => {
  focusManager.setFocused(undefined);
  vi.useRealTimers();
});

test('a hidden window goes on reading what it tells you about, and not the watchlist', async () => {
  vi.useFakeTimers();
  const asked = new Map<string, number>();
  const count = (body: unknown) => (url: URL) => {
    const key = url.pathname + (url.searchParams.get('symbols') ?? '');
    asked.set(key, (asked.get(key) ?? 0) + 1);
    return Promise.resolve(Response.json(body));
  };
  stubApi({
    '/api/inbox': count({ messages: [], unread: 0 }),
    '/api/alerts': count(alertsBody(0)),
    '/api/accounts/notes': count({ seq: 0, log: [] }),
    '/api/leaderboard/position': count({
      families: [],
      run: { status: 'running', done: 1, total: 4 },
      running: 'position',
      saved: [],
      sectors: [],
    }),
    '/api/backfill': count({
      running: true,
      current: { symbol: 'AAPL', series: '5m' },
      done_days: 5,
      total_days: 10,
      rows: [],
    }),
    '/api/watchlists/holdings': { body: { watchlists: [] } },
    '/api/watchlists': {
      body: {
        watchlists: [
          {
            name: 'Tech',
            revision: 0,
            updated_at: '',
            sections: [{ title: 'T', symbols: ['MSFT'] }],
          },
        ],
      },
    },
    '/api/quotes': count([]),
  });
  useWatchlistStore.setState({ active: 'Tech' });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  render(<Asks />, { wrapper });
  await act(() => vi.advanceTimersByTimeAsync(100));
  focusManager.setFocused(false);
  const before = new Map(asked);
  await act(() => vi.advanceTimersByTimeAsync(130_000));

  const more = [...asked].filter(([key, n]) => n > (before.get(key) ?? 0)).map(([key]) => key);
  expect(more.sort()).toEqual([
    '/api/accounts/notes',
    '/api/alerts',
    '/api/backfill',
    '/api/inbox',
    '/api/leaderboard/position',
    '/api/quotesAAPL',
  ]);
  expect(asked.get('/api/quotesAAPL,MSFT')).toBe(1);
});
