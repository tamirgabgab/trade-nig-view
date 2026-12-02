import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import { useChartIndicators } from '../components/useChartIndicators.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useIndicatorComputes, type ComputeRequestBody } from './indicators.ts';

const body = (change: Partial<ComputeRequestBody> = {}): ComputeRequestBody => ({
  symbol: 'AAPL',
  interval: '1m',
  id: 'sma',
  params: { length: 20 },
  start: 1_000,
  end: 2_000,
  adjusted: true,
  transform: 'none',
  extended: false,
  ...change,
});

/** The backend: answers the first request at once, then holds every later one until released. */
function stubCompute() {
  let calls = 0;
  const held: (() => void)[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(() => {
      calls += 1;
      const response = new Response(
        JSON.stringify({
          id: 'sma',
          params: { length: 20 },
          time: [1_000],
          outputs: { value: [calls] },
          warmup: 0,
          display_shift: 0,
        }),
        { headers: { 'Content-Type': 'application/json' } },
      );
      if (calls === 1) return Promise.resolve(response);
      return new Promise<Response>((resolve) => {
        held.push(() => {
          resolve(response);
        });
      });
    }),
  );
  return held;
}

let client = new QueryClient();
beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});
function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe('useIndicatorComputes (V5a-1, V5a-2)', () => {
  it('keeps an instance’s values while its next request on the same data loads', async () => {
    stubCompute();
    const { result, rerender } = renderHook(({ requests }) => useIndicatorComputes(requests), {
      wrapper,
      initialProps: { requests: [{ uid: 'a', body: body() }] },
    });
    await waitFor(() => {
      expect(result.current[0]?.data?.outputs['value']).toEqual([1]);
    });
    // The minute refresh moves the end: the line stays while the new values load.
    rerender({ requests: [{ uid: 'a', body: body({ end: 2_060 }) }] });
    expect(result.current[0]?.isFetching).toBe(true);
    expect(result.current[0]?.data?.outputs['value']).toEqual([1]);
    // A length edit too.
    rerender({ requests: [{ uid: 'a', body: body({ params: { length: 30 } }) }] });
    expect(result.current[0]?.data?.outputs['value']).toEqual([1]);
  });

  it('never keeps them across data sets or instances', async () => {
    stubCompute();
    const { result, rerender } = renderHook(({ requests }) => useIndicatorComputes(requests), {
      wrapper,
      initialProps: { requests: [{ uid: 'a', body: body() }] },
    });
    await waitFor(() => {
      expect(result.current[0]?.data).toBeDefined();
    });
    // Another symbol: the old values would sit on the wrong bars.
    rerender({ requests: [{ uid: 'a', body: body({ symbol: 'TSLA' }) }] });
    expect(result.current[0]?.data).toBeUndefined();
    rerender({ requests: [{ uid: 'a', body: body({ extended: true }) }] });
    expect(result.current[0]?.data).toBeUndefined();
    // Another instance on the same data has values of its own.
    rerender({ requests: [{ uid: 'b', body: body({ end: 2_060 }) }] });
    expect(result.current[0]?.data).toBeUndefined();
  });

  it('looks for a placeholder only while an instance has no values', async () => {
    stubCompute();
    const { result, rerender } = renderHook(
      () => useIndicatorComputes([{ uid: 'a', body: body() }]),
      { wrapper },
    );
    await waitFor(() => {
      expect(result.current[0]?.data).toBeDefined();
    });
    const findAll = vi.spyOn(client.getQueryCache(), 'findAll');
    rerender();
    expect(findAll).not.toHaveBeenCalled();
  });

  it('gives every instance a key of its own (no duplicate-query warning)', () => {
    // The registry still loading: every instance has no request yet.
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>(() => undefined)),
    );
    useIndicatorStore.setState({
      instances: ['a', 'b'].map((uid) => ({
        uid,
        id: 'sma',
        params: { length: 20 },
        styles: {},
        visible: true,
      })),
    });
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const { instances } = useIndicatorStore.getState();
    renderHook(() => useChartIndicators(null, [], instances), { wrapper });
    expect(warn.mock.calls.flat().join(' ')).not.toMatch(/Duplicate Queries/);
  });
});
