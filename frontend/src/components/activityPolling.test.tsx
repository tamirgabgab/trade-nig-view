import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { Activity, useState } from 'react';

/**
 * UX5 keeps a visited page mounted under a hidden `<Activity>`: its state stays, its effects (a
 * query's polling among them) stop, and on return what is stale is fetched again.
 */
/** How many times the query ran (module state: a component may not change its props). */
const fetches = { count: 0 };

function Polled() {
  const [typed, setTyped] = useState('');
  const q = useQuery({
    queryKey: ['polled'],
    queryFn: () => {
      fetches.count += 1;
      return Promise.resolve(fetches.count);
    },
    refetchInterval: 1000,
    staleTime: 500,
  });
  return (
    <>
      <p>data {q.data ?? '—'}</p>
      <input
        aria-label="typed"
        value={typed}
        onChange={(e) => {
          setTyped(e.target.value);
        }}
      />
    </>
  );
}

describe('a hidden page (React Activity)', () => {
  it('keeps its state, stops polling, and refetches when shown again', async () => {
    vi.useFakeTimers();
    fetches.count = 0;
    const client = new QueryClient();
    const view = (mode: 'visible' | 'hidden') => (
      <QueryClientProvider client={client}>
        <Activity mode={mode}>
          <Polled />
        </Activity>
      </QueryClientProvider>
    );
    const { rerender } = render(view('visible'));
    await act(() => vi.advanceTimersByTimeAsync(3100));
    const whileShown = fetches.count;
    expect(whileShown).toBeGreaterThanOrEqual(3);
    fireEvent.change(screen.getByLabelText('typed'), { target: { value: 'kept' } });

    rerender(view('hidden'));
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(fetches.count).toBe(whileShown);

    rerender(view('visible'));
    await act(() => vi.advanceTimersByTimeAsync(50));
    expect(fetches.count).toBe(whileShown + 1);
    expect(screen.getByLabelText<HTMLInputElement>('typed').value).toBe('kept');
    vi.useRealTimers();
  });
});
