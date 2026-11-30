import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import { useLab, useLabs, type LabRequest } from './lab.ts';

const request = (seed: number, horizon = 10): LabRequest => ({
  source: { kind: 'synthetic', scenario: 'reversal', seed, bars: 1000, interval: '1D' },
  indicators: [],
  conditions: [],
  horizon,
});

let client = new QueryClient();
beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});
function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe('useLabs (V5c-1)', () => {
  it("keeps each lab's result while its next one loads (no blank edge column)", async () => {
    let calls = 0;
    vi.stubGlobal(
      'fetch',
      vi.fn(() => {
        calls += 1;
        if (calls > 2) return new Promise<Response>(() => undefined);
        const body = { time: [calls], open: [], high: [], low: [], close: [], indicators: [] };
        return Promise.resolve(
          new Response(JSON.stringify(body), {
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }),
    );
    const { result, rerender } = renderHook(
      ({ seed }) => useLabs([request(seed), request(seed, 20)]),
      {
        wrapper,
        initialProps: { seed: 1 },
      },
    );
    await waitFor(() => {
      expect(result.current.every((r) => r.data !== undefined)).toBe(true);
    });
    const before = result.current.map((r) => r.data?.time);
    // Another seed: both labs ask again; their last results stay meanwhile.
    rerender({ seed: 2 });
    expect(result.current.map((r) => r.isFetching)).toEqual([true, true]);
    expect(result.current.map((r) => r.data?.time)).toEqual(before);
  });

  it('shares a run with the same lab elsewhere on the page', async () => {
    const fetch = vi.fn(() =>
      Promise.resolve(
        new Response(
          JSON.stringify({ time: [1], open: [], high: [], low: [], close: [], indicators: [] }),
          { headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    );
    vi.stubGlobal('fetch', fetch);
    const { result } = renderHook(() => [useLab(request(1)), ...useLabs([request(1)])], {
      wrapper,
    });
    await waitFor(() => {
      expect(result.current.every((r) => r.data !== undefined)).toBe(true);
    });
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
