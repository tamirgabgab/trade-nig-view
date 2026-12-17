import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { DEFAULT_COSTS } from '../api/backtest.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { SavedRuns } from './SavedRuns.tsx';

const STRATEGY = { kind: 'python', profile: 'position', module: 'm', description: '' };

const row = (id: number, kept: boolean, total: number) => ({
  id,
  ran_at: '2026-12-17T10:00:00+02:00',
  name: kept ? 'Mine' : null,
  kept,
  size: 1000,
  summary: {
    symbol: 'AAPL',
    interval: '1D',
    strategy: 'Cross',
    profile: 'position',
    first: '2020-12-29',
    last: '2021-01-05',
    bars: 5,
    capital: 100_000,
    total_return: total,
    buy_and_hold_return: 0.05,
    sharpe: 1,
    max_drawdown: -0.1,
    trades: 2,
    code: null,
  },
});

const metrics = {
  net_profit: 0,
  total_return: 0,
  cagr: null,
  volatility: null,
  sharpe: null,
  sortino: null,
  max_drawdown: 0,
  max_drawdown_bars: 0,
  calmar: null,
  trades: 0,
  win_rate: null,
  profit_factor: null,
  expectancy: null,
  avg_r: null,
  exposure: 0,
};
const REQUEST = {
  symbol: 'AAPL',
  interval: '1D',
  strategy: STRATEGY,
  settings: DEFAULT_COSTS,
  start: '2020-12-29',
  until: null,
};

describe('SavedRuns (XY2)', () => {
  let sent: { method: string; path: string; body: unknown }[];
  let rows: ReturnType<typeof row>[];

  beforeEach(() => {
    sent = [];
    rows = [row(1, false, 0.1), row(2, true, -0.04), row(3, false, 0.2)];
    useStrategyStore.setState({ run: null, compare: null, resultsOpen: false });
    useUiStore.setState({ toast: null });
    const record = (url: URL, init?: RequestInit) => {
      const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as unknown) : null;
      sent.push({ method: init?.method ?? 'GET', path: url.pathname, body });
    };
    stubApi({
      '/api/backtest/runs': () => jsonResponse(rows),
      '/api/backtest/runs/1': (url, init) => {
        record(url, init);
        if (init?.method === 'DELETE') {
          rows = rows.filter((r) => r.id !== 1);
          return Promise.resolve(new Response(null, { status: 204 }));
        }
        if (init?.method === 'PATCH') return jsonResponse({ ...row(1, true, 0.1), name: 'Best' });
        return jsonResponse({
          ...row(1, false, 0.1),
          request: REQUEST,
          response: {
            symbol: 'AAPL',
            interval: '1D',
            strategy: metrics,
            buy_and_hold: metrics,
            hindsight: {},
            decisions: {},
            sides: {},
          },
        });
      },
      '/api/backtest/runs/1/restore': (url, init) => {
        record(url, init);
        rows = [row(1, false, 0.1), ...rows];
        return jsonResponse(row(1, false, 0.1));
      },
    });
  });

  it('lists the kept runs first, with their returns against buy-and-hold', async () => {
    renderWithQuery(<SavedRuns />);
    const table = await screen.findByRole('table', { name: 'Saved runs' });
    const lines = within(table).getAllByRole('row').slice(1);
    expect(lines[0]).toHaveTextContent('Mine · AAPL 1D · kept29/12/2020–05/01/2021−4.00%+5.00%');
    expect(lines[1]).toHaveTextContent('Cross · AAPL 1D29/12/2020–05/01/2021+10.00%+5.00%');
  });

  it('opens a run as it was saved, without running it again', async () => {
    const user = userEvent.setup();
    renderWithQuery(<SavedRuns />);
    const table = await screen.findByRole('table', { name: 'Saved runs' });
    const first = within(table).getAllByRole('row')[2];
    await user.click(within(first as HTMLElement).getByRole('button', { name: /^Open/ }));
    await waitFor(() => {
      expect(useStrategyStore.getState().run?.saved).toBe(1);
    });
    const run = useStrategyStore.getState().run;
    expect(run?.query.start).toBe('2020-12-29');
    expect(useStrategyStore.getState().resultsOpen).toBe(true);
  });

  it('keeps a run under a name', async () => {
    const user = userEvent.setup();
    renderWithQuery(<SavedRuns />);
    const table = await screen.findByRole('table', { name: 'Saved runs' });
    const first = within(table).getAllByRole('row')[2] as HTMLElement;
    await user.click(within(first).getByRole('button', { name: 'Keep' }));
    const name = within(first).getByRole('textbox', { name: 'Run name' });
    expect(name).toHaveValue('Cross');
    await user.clear(name);
    await user.type(name, 'Best{Enter}');
    await waitFor(() => {
      expect(sent).toContainEqual({
        method: 'PATCH',
        path: '/api/backtest/runs/1',
        body: { name: 'Best', kept: true },
      });
    });
  });

  it('deletes a run, and Undo puts it back', async () => {
    const user = userEvent.setup();
    renderWithQuery(<SavedRuns />);
    await screen.findByRole('table', { name: 'Saved runs' });
    await user.click(screen.getByRole('button', { name: 'Delete run 1, Cross · AAPL 1D' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Deleted the run Cross · AAPL 1D.');
    });
    expect(sent.at(-1)).toMatchObject({ method: 'DELETE' });
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(sent.at(-1)).toMatchObject({ method: 'POST', path: '/api/backtest/runs/1/restore' });
    });
  });

  it('compares the last two runs picked', async () => {
    const user = userEvent.setup();
    renderWithQuery(<SavedRuns />);
    await screen.findByRole('table', { name: 'Saved runs' });
    const compare = screen.getByRole('button', { name: 'Compare' });
    expect(compare).toBeDisabled();
    const picks = screen.getAllByRole('checkbox');
    for (const pick of picks) await user.click(pick); // three: the first falls out
    await user.click(compare);
    expect(useStrategyStore.getState().compare).toEqual([1, 3]);
    expect(useStrategyStore.getState().resultsTab).toBe('compare');
  });
});
