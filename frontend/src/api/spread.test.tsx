import { screen, waitFor } from '@testing-library/react';

import { renderWithQuery } from '../test/render.tsx';
import { CHUNK_S, chunksOf, parseSpread, useSpread } from './spread.ts';

const DAY = Date.parse('2026-11-24T14:30:00Z') / 1000; // a session's open, long past

function Pane({ chunks }: { chunks: number[] }) {
  const spread = useSpread('AAPL', '5s', chunks, true);
  const times = [...spread.byTime.keys()].sort((a, b) => a - b);
  return (
    <p>
      {spread.loaded}/{spread.total}: {times.map((t) => t - DAY).join(',')}
    </p>
  );
}

describe('spread pane data', () => {
  it('reads the bars of the response', () => {
    expect(parseSpread({ symbol: 'AAPL', bars: [{ time: 5, cents: 2, bps: 1.5 }] })).toEqual([
      { time: 5, cents: 2, bps: 1.5 },
    ]);
    expect(() => parseSpread({})).toThrow('/api/spread');
  });

  it('lists the chunks of the bars, newest first', () => {
    expect(chunksOf([DAY + 299, DAY, DAY + 300, DAY + 905])).toEqual([DAY + 900, DAY + 300, DAY]);
  });

  it('asks one chunk at a time, the newest first', async () => {
    const asked: number[] = [];
    let open = 0;
    let most = 0;
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        const start = Number(new URL(url, 'http://x').searchParams.get('start'));
        asked.push(start - DAY);
        open += 1;
        most = Math.max(most, open);
        await new Promise((resolve) => setTimeout(resolve, 5));
        open -= 1;
        const bars = [{ time: start, cents: 2, bps: 2 }];
        return new Response(JSON.stringify({ symbol: 'AAPL', interval: '5s', bars }), {
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );
    renderWithQuery(<Pane chunks={[DAY + 600, DAY + 300, DAY]} />);
    expect(await screen.findByText('3/3: 0,300,600')).toBeInTheDocument();
    expect(asked).toEqual([600, 300, 0]);
    expect(most).toBe(1);
  });

  it('asks a chunk loaded just before the backend stores it whole once more', async () => {
    const chunk = DAY + 600;
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime((chunk + CHUNK_S + 16 * 60 - 1) * 1000); // one second before it is whole
    const answer = vi.fn(() =>
      Promise.resolve(
        new Response(
          JSON.stringify({
            symbol: 'AAPL',
            interval: '5s',
            bars: [{ time: chunk, cents: 2, bps: 2 }],
          }),
          { headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    );
    vi.stubGlobal('fetch', answer);
    try {
      renderWithQuery(<Pane chunks={[chunk]} />);
      expect(await screen.findByText('1/1: 600')).toBeInTheDocument();
      await vi.advanceTimersByTimeAsync(75_000); // the refresh and a tick
      await waitFor(() => {
        expect(answer).toHaveBeenCalledTimes(2);
      });
    } finally {
      vi.useRealTimers();
    }
  });

  it('stops at a chunk that fails and says why', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          new Response(JSON.stringify({ detail: 'No spread for AAPL', code: 'data_unavailable' }), {
            status: 503,
            headers: { 'Content-Type': 'application/json' },
          }),
        ),
      ),
    );
    function Failing() {
      const spread = useSpread('AAPL', '5s', [DAY + 300, DAY], true);
      return <p>{spread.error?.message ?? 'no error'}</p>;
    }
    renderWithQuery(<Failing />);
    await waitFor(() => {
      expect(screen.getByText(/No spread for AAPL/)).toBeInTheDocument();
    });
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
