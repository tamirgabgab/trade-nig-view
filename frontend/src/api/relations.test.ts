import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import { createElement, type ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse, stubApi } from '../test/render.tsx';
import { useStockFactors } from './relations.ts';

// The backend reads its saved Settings, so a change waiting to be saved goes first (QB9's review).
let release: () => void = () => undefined;
vi.mock('../store/settingsSync.ts', () => ({
  savedNow: () =>
    new Promise<void>((resolve) => {
      release = resolve;
    }),
}));

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('the relations queries', () => {
  it('send the change waiting to be saved before they ask', async () => {
    const asked: string[] = [];
    stubApi({
      '/api/relations/factors': () => {
        asked.push('factors');
        return jsonResponse({ rows: [] });
      },
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(() => useStockFactors('AAPL'), { wrapper });
    await new Promise((r) => setTimeout(r, 20));
    expect(asked).toEqual([]);
    release();
    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
    expect(asked).toEqual(['factors']);
  });
});
