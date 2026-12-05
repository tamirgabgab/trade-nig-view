import { fireEvent, screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { Board, Ticket } from '../api/agents.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { TicketWhy } from './TicketWhy.tsx';

const TICKET = {
  symbol: 'AAPL',
  time: '2026-11-13',
  action: 'buy',
  forecast: { horizon: 5, p_up: 57.3, expected: 0.42 },
  exits: { stop: 220 },
} as unknown as Ticket;
const BOARD = { profile: 'position', model: 'Position — v1' } as unknown as Board;
const USAGE = {
  model: 'claude-opus-5-5',
  calls: 1,
  input_tokens: 900,
  output_tokens: 120,
  cache_read_tokens: 3000,
  cache_write_tokens: 0,
  cost_usd: 0.004,
};
const WHY = {
  text: 'Up {p_up} over {horizon} bars, a stop at {stop}; it buys ({action}).',
  facts: { p_up: 57.3, horizon: 5, stop: 220, action: 'buy' },
  made_at: '2026-11-13T22:00:00+00:00',
  usage: USAGE,
};
const ON = { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Claude Opus 5.5' }] };

/** Explain, once it can be pressed (Claude's state and the kept explanation are read first). */
async function explain() {
  const button = await screen.findByRole('button', { name: 'Explain' });
  await waitFor(() => {
    expect(button).toBeEnabled();
  });
  fireEvent.click(button);
}

describe('TicketWhy', () => {
  it('says how to turn Claude on, and nothing breaks without it', async () => {
    stubApi({});
    renderWithQuery(<TicketWhy ticket={TICKET} board={BOARD} />);
    expect(
      await screen.findByText(/Claude is off, so it cannot explain a recommendation/),
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Explain' })).toBeNull();
  });

  it('explains on Explain, every number filled as the card shows it', async () => {
    let sent: unknown = null;
    stubApi({
      '/api/assistant': { body: ON },
      '/api/recommendations/position/calibration': { body: { model: null } },
      '/api/recommendations/position/why': (_url, init) => {
        if (init?.method !== 'POST') return jsonResponse(null);
        sent = JSON.parse(init.body as string);
        return jsonResponse(WHY);
      },
    });
    renderWithQuery(<TicketWhy ticket={TICKET} board={BOARD} />);
    await explain();
    expect(
      await screen.findByText('Up 57.30% over 5 bars, a stop at 220.00; it buys (Buy).'),
    ).toBeInTheDocument();
    expect(sent).toMatchObject({ board_model: 'Position — v1', ticket: { symbol: 'AAPL' } });
  });

  it('shows the kept explanation, and Explain again replaces it when the numbers changed', async () => {
    const changed = { ...WHY, text: 'Now up {p_up}.', facts: { p_up: 61.2 } };
    stubApi({
      '/api/assistant': { body: ON },
      '/api/recommendations/position/calibration': { body: { model: null } },
      '/api/recommendations/position/why': (_url, init) =>
        jsonResponse(init?.method === 'POST' ? changed : WHY),
    });
    renderWithQuery(<TicketWhy ticket={TICKET} board={BOARD} />);
    expect(await screen.findByText(/^Up 57.30%/)).toBeInTheDocument();
    expect(
      screen.getByText(/kept as it is while the card’s numbers are the same/),
    ).toBeInTheDocument();
    await explain();
    expect(await screen.findByText('Now up 61.20%.')).toBeInTheDocument();
  });

  it('keeps showing a kept explanation with Claude off, with no Explain', async () => {
    stubApi({ '/api/recommendations/position/why': { body: WHY } });
    renderWithQuery(<TicketWhy ticket={TICKET} board={BOARD} />);
    expect(await screen.findByText(/^Up 57.30%/)).toBeInTheDocument();
    // Explain shows until Claude's state is read: gone, the state is known (off).
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Explain' })).toBeNull();
    });
    expect(screen.queryByText(/Claude is off/)).toBeNull();
  });

  it('says why an explanation failed', async () => {
    stubApi({
      '/api/assistant': { body: ON },
      '/api/recommendations/position/why': (_url, init) =>
        init?.method === 'POST'
          ? jsonResponse({ detail: 'Claude declined to answer' }, 422)
          : jsonResponse(null),
    });
    renderWithQuery(<TicketWhy ticket={TICKET} board={BOARD} />);
    await explain();
    expect(await screen.findByRole('alert')).toHaveTextContent('Claude declined to answer');
  });
});
