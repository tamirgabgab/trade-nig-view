import { fireEvent, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { MacroHistoryCard } from './MacroHistoryCard.tsx';

const series = (id: string, over: Record<string, unknown> = {}) => ({
  id,
  name: id === 'boi_rate' ? 'Bank of Israel rate' : 'Inflation over 12 months',
  unit: '%',
  shape: id === 'boi_rate' ? 'steps' : 'monthly',
  note: 'A note',
  stale: false,
  error: null,
  points: [
    { date: '2016-12-03', value: 0.1 },
    { date: '2023-01-02', value: 3.25 },
  ],
  ...over,
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Israel's macro history", () => {
  it('charts each series with its last value, and asks for another range', async () => {
    stubFetchJson(200, [
      series('boi_rate'),
      series('inflation', { points: [{ date: '2026-10-01', value: 2.5 }] }),
      series('mortgage_fixed_cpi', { name: 'New mortgages', points: [], error: 'No data' }),
    ]);
    renderWithQuery(<MacroHistoryCard />);
    // A step's date is its day; a monthly value's, its month.
    expect(
      await screen.findByRole('img', { name: 'Bank of Israel rate: 3.25% on 02/01/2023' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: 'Inflation over 12 months: 2.50% on 10/2026' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Not available: No data')).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: 'The real rate, and what was known when' }),
    ).toHaveAttribute('href', '#real-rate');
    const urls = () => vi.mocked(globalThis.fetch).mock.calls.map((call) => call[0] as string);
    expect(urls()[0]).toMatch(/\/api\/markets\/macro\/history\?years=10$/);
    fireEvent.change(screen.getByRole('combobox', { name: 'Range' }), {
      target: { value: 'all' },
    });
    await vi.waitFor(() => {
      expect(urls().at(-1)).toMatch(/\/api\/markets\/macro\/history$/);
    });
  });
});
