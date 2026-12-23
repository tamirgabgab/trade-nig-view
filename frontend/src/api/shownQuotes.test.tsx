import { act, renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

import { useChartStore } from '../store/chartStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { jsonResponse, stubApi } from '../test/render.tsx';
import { useShownQuotes } from './market.ts';

const list = (name: string, symbols: string[]) => ({
  name,
  revision: 0,
  updated_at: '',
  sections: [{ title: name, symbols }],
});

test('an account’s holdings list, shown, is the one quoted (XY16)', async () => {
  const asked: string[] = [];
  stubApi({
    '/api/watchlists': { body: { watchlists: [list('Tech', ['MSFT', 'NVDA'])] } },
    '/api/watchlists/holdings': {
      body: { watchlists: [list('Holdings: IBKR', ['AAPL', 'SPY'])] },
    },
    '/api/quotes': (url) => {
      asked.push(url.searchParams.get('symbols') ?? '');
      return Promise.resolve(jsonResponse([]));
    },
  });
  useChartStore.setState({ symbol: 'QQQ' });
  useWatchlistStore.setState({ active: 'Holdings: IBKR' });
  const client = new QueryClient();
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  renderHook(useShownQuotes, { wrapper });
  await waitFor(() => {
    expect(asked).toContain('QQQ,AAPL,SPY');
  });
});

test('another symbol of the shown list, charted, asks for no quotes again (FL1)', async () => {
  const asked: string[] = [];
  stubApi({
    '/api/watchlists': { body: { watchlists: [list('Tech', ['MSFT', 'NVDA'])] } },
    '/api/watchlists/holdings': { body: { watchlists: [] } },
    '/api/quotes': (url) => {
      asked.push(url.searchParams.get('symbols') ?? '');
      return Promise.resolve(jsonResponse([]));
    },
  });
  useChartStore.setState({ symbol: 'MSFT' });
  useWatchlistStore.setState({ active: 'Tech' });
  const client = new QueryClient();
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  const { result } = renderHook(useShownQuotes, { wrapper });
  await waitFor(() => {
    expect(result.current.isSuccess).toBe(true);
  });
  act(() => {
    useChartStore.getState().setSymbol('NVDA');
  });
  act(() => {
    useChartStore.getState().setSymbol('QQQ'); // not in the list: asked with it
  });
  await waitFor(() => {
    expect(asked).toEqual(['MSFT,NVDA', 'QQQ,MSFT,NVDA']);
  });
});
