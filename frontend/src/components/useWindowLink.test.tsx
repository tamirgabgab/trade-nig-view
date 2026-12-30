import { act, renderHook, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

import { useAddTransaction } from '../api/ledger.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ModalShell } from './ModalShell.tsx';
import { useWindowLink } from './useWindowLink.ts';

const said: unknown[] = [];
let hear: (message: unknown) => void;
beforeEach(() => {
  said.length = 0;
  useChartStore.setState(useChartStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  vi.stubGlobal(
    'BroadcastChannel',
    class {
      set onmessage(on: (event: { data: unknown }) => void) {
        hear = (data) => {
          on({ data });
        };
      }
      postMessage = (message: unknown) => said.push(message);
      close = () => undefined;
    },
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
});

function MainWindow({ dialog }: { dialog: boolean }) {
  useWindowLink();
  return dialog ? (
    <ModalShell title="A page’s own" onClose={() => undefined}>
      typing
    </ModalShell>
  ) : null;
}

test('a symbol sent from another window waits for a page’s own dialog (DH9)', async () => {
  const { rerender, client } = renderWithQuery(<MainWindow dialog />);
  const again = (dialog: boolean) => {
    rerender(
      <QueryClientProvider client={client}>
        <MainWindow dialog={dialog} />
      </QueryClientProvider>,
    );
  };
  hear({ kind: 'chart', symbol: 'NVDA', place: {} });
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toMatch(/waits/);
  });
  expect(screen.getByText('typing')).toBeInTheDocument();
  expect(useChartStore.getState().symbol).not.toBe('NVDA');
  again(false);
  await waitFor(() => {
    expect(useChartStore.getState().symbol).toBe('NVDA');
  });
});

test('a change of the ledger in one window is read again in the others, Today too (DH9)', async () => {
  const client = new QueryClient();
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  const keys = [['ledger', 'overview'], ['today'], ['bars']];
  const fresh = () => {
    for (const key of keys) client.setQueryData(key, 1);
  };
  const old = () => keys.map((key) => client.getQueryState(key)?.isInvalidated);
  const { result } = renderHook(
    () => {
      useWindowLink();
      return useAddTransaction();
    },
    { wrapper },
  );
  fresh();
  act(() => {
    hear({ kind: 'ledger' });
  });
  expect(old()).toEqual([true, true, false]);
  // Its own change is said to the others, and Today here is read again.
  fresh();
  stubApi({ '/api/ledger/transactions': () => jsonResponse({ id: 1 }) });
  await act(async () => {
    await result.current.mutateAsync({} as never);
  });
  expect(said).toContainEqual({ kind: 'ledger' });
  expect(old()).toEqual([true, true, false]);
});
