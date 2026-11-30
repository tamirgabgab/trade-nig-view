import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import { barsBody } from '../test/render.tsx';
import { useBarHistory } from './bars.ts';

const bar = (time: number) => ({ time, open: 1, high: 1, low: 1, close: 1, volume: 0 });

let client = new QueryClient();
beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});
function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe('useBarHistory (V5a-6)', () => {
  it('keeps a refresh that lands while an older page loads', async () => {
    // The first page has older history; the older page is held until released; a refresh of the
    // newest page brings a new minute bar.
    let releaseOlder: () => void = () => undefined;
    const body = (times: number[], more: boolean) =>
      new Response(
        JSON.stringify({ ...barsBody('AAPL', '1m', times.map(bar)), has_more_before: more }),
        {
          headers: { 'Content-Type': 'application/json' },
        },
      );
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.includes('before=')) {
          return new Promise<Response>((resolve) => {
            releaseOlder = () => {
              resolve(body([60, 120], false));
            };
          });
        }
        if (url.includes('limit=5000')) return Promise.resolve(body([180, 240], true));
        return Promise.resolve(body([180, 240, 300], true));
      }),
    );
    const { result } = renderHook(
      () =>
        useBarHistory({ symbol: 'AAPL', interval: '1m', adjusted: true, transform: 'none' }, true),
      { wrapper },
    );
    await waitFor(() => {
      expect(result.current.bars.map((b) => b.time)).toEqual([180, 240]);
    });
    act(() => {
      result.current.loadOlder();
    });
    act(() => {
      result.current.refreshNewest();
    });
    await waitFor(() => {
      expect(result.current.bars.map((b) => b.time)).toEqual([180, 240, 300]);
    });
    act(() => {
      releaseOlder();
    });
    await waitFor(() => {
      expect(result.current.bars.map((b) => b.time)).toEqual([60, 120, 180, 240, 300]);
    });
  });
});
