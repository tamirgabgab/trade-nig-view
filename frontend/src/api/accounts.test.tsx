import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { stubApi } from '../test/render.tsx';
import { useAccountNotes } from './accounts.ts';

const SEEN = 'chartlab.accountNotes.seen';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function notes(seq: number) {
  const note = (n: number) => ({
    seq: n,
    wall: '2026-12-03T21:20:00+00:00',
    kind: 'account',
    profile: 'position',
    account: 'a1',
    title: `Position account: ${String(n)} order`,
    body: 'Buy AAPL at the next open',
  });
  return { seq, log: Array.from({ length: seq }, (_, i) => note(i + 1)) };
}

function mount(seq: number): QueryClient {
  stubApi({ '/api/accounts/notes': () => Promise.resolve(Response.json(notes(seq))) });
  const client = new QueryClient();
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  renderHook(useAccountNotes, { wrapper });
  return client;
}

describe('useAccountNotes', () => {
  it('starts from the notes it finds on a first visit', async () => {
    const client = mount(2);
    await waitFor(() => {
      expect(client.getQueryData(['account-notes'])).toBeDefined();
    });
    expect(useUiStore.getState().toast).toBeNull();
    expect(localStorage.getItem(SEEN)).toBe('2');
  });

  it('shows the notes made while the page was closed, after a visit that saw none', async () => {
    localStorage.setItem(SEEN, '0');
    mount(2);
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe(
        'Position account: 2 order: Buy AAPL at the next open (and 1 more)',
      );
    });
    // Marked as seen only once the toast is on screen (U-1).
    expect(localStorage.getItem(SEEN)).toBe('0');
    useUiStore.getState().toast?.shown?.();
    expect(localStorage.getItem(SEEN)).toBe('2');
  });
});
