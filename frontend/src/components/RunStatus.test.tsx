import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { useJobStore } from '../store/jobStore.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { RunStatus } from './RunStatus.tsx';

const run = (here: boolean) => ({
  id: 'planner:compare',
  label: 'Compare',
  pct: 34.6,
  left: 12.2,
  show: () => {
    useUiStore.getState().openPage('planner', 'compare');
  },
  here: () => here,
});

describe('RunStatus (UX6)', () => {
  beforeEach(() => {
    useJobStore.setState({ runs: [] });
    useProfileStore.setState({ profile: 'position', portfolio: false });
    useUiStore.setState({ toast: null, view: 'chart', pageTabs: {} });
    stubApi({
      '/api/leaderboard/position': () =>
        jsonResponse({ families: [], run: null, running: null, saved: [], sectors: [] }),
      '/api/backfill': () => jsonResponse({ running: false, current: null, rows: [] }),
    });
  });

  it('shows a run with its share done; a click goes to its screen', async () => {
    renderWithQuery(<RunStatus short={false} />);
    act(() => {
      useJobStore.getState().track(run(false));
    });
    const chip = screen.getByRole('button', { name: 'Compare 34% done: show it' });
    expect(chip).toHaveAttribute('title', 'Compare. About 12 s left: click to see it');
    await userEvent.setup().click(chip);
    expect(useUiStore.getState()).toMatchObject({
      view: 'planner',
      pageTabs: { planner: 'compare' },
    });
  });

  it('says "done" with Show only when its screen is not the one looked at', () => {
    renderWithQuery(<RunStatus short={false} />);
    act(() => {
      useJobStore.getState().track(run(true));
      useJobStore.getState().end('planner:compare', 'Compare done');
    });
    expect(useUiStore.getState().toast).toBeNull();
    act(() => {
      useJobStore.getState().track(run(false));
      useJobStore.getState().end('planner:compare', 'Compare done');
    });
    expect(screen.queryByRole('button', { name: /Compare/ })).toBeNull();
    const toast = useUiStore.getState().toast;
    expect(toast?.message).toBe('Compare done');
    act(() => {
      toast?.action?.run();
    });
    expect(useUiStore.getState().view).toBe('planner');
  });

  it('the Backfill chip opens its table, the Data quality tab (UX13)', async () => {
    stubApi({
      '/api/leaderboard/position': () =>
        jsonResponse({ families: [], run: null, running: null, saved: [], sectors: [] }),
      '/api/backfill': () =>
        jsonResponse({
          running: true,
          current: { symbol: 'AAPL', series: '5m' },
          done_days: 5,
          total_days: 10,
          rows: [],
        }),
    });
    useUiStore.setState({ view: 'markets', sidebarTab: 'watchlist' });
    renderWithQuery(<RunStatus short={false} />);
    await userEvent.setup().click(await screen.findByRole('button', { name: /^Backfill 50%/ }));
    expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'quality' });
  });

  it('sees a later run on the current profile after one on another profile (UX6)', async () => {
    // Swing runs while the shared profile is Position; then Position runs.
    let phase = 1;
    const board = (running: string | null, status: string | null) =>
      jsonResponse({
        families: [],
        run: status === null ? null : { status, done: 1, total: 2 },
        running,
        saved: [],
        sectors: [],
      });
    stubApi({
      '/api/leaderboard/position': () =>
        phase === 1
          ? board('swing', null)
          : phase === 2
            ? board(null, null)
            : board('position', 'running'),
      '/api/leaderboard/swing': () =>
        phase === 1 ? board('swing', 'running') : board(null, 'done'),
      '/api/backfill': () => jsonResponse({ running: false, current: null, rows: [] }),
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <RunStatus short={false} />
      </QueryClientProvider>,
    );
    expect(await screen.findByRole('button', { name: /^Leaderboard 50% done/ })).toBeVisible();
    phase = 2;
    await waitFor(
      () => {
        expect(screen.queryByRole('button', { name: /^Leaderboard/ })).toBeNull();
      },
      { timeout: 5000 },
    );
    phase = 3;
    // Position's run starts from its panel, which reads its board again.
    await act(() => client.invalidateQueries({ queryKey: ['leaderboard', 'position'] }));
    expect(await screen.findByRole('button', { name: /^Leaderboard 50% done/ })).toBeVisible();
  }, 10_000);

  it("shows the portfolio's run and a robustness check; a click goes to their board (BT3)", async () => {
    let running: string | null = 'portfolio';
    let status = 'running';
    stubApi({
      '/api/leaderboard/position': () =>
        jsonResponse({
          families: [],
          run: null,
          running,
          passport:
            running === 'portfolio'
              ? null
              : { board: 'swing', row: 'ma:long', status, done: 3, total: 12 },
          saved: [],
          sectors: [],
        }),
      '/api/trend-portfolio': () =>
        jsonResponse({
          defaults: {},
          run: { status: running === 'portfolio' ? 'running' : 'done', done: 4, total: 8 },
          running,
          passport: null,
        }),
      '/api/backfill': () => jsonResponse({ running: false, current: null, rows: [] }),
    });
    useUiStore.setState({ view: 'markets', sidebarTab: 'watchlist' });
    const { client } = renderWithQuery(<RunStatus short={false} />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: /^Portfolio 50% done/ }));
    expect(useProfileStore.getState()).toMatchObject({ portfolio: true, profile: 'position' });
    expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'strategy' });
    useUiStore.setState({ view: 'markets' });
    running = 'passport';
    await act(() => client.invalidateQueries({ queryKey: ['leaderboard'] }));
    expect(await screen.findByRole('button', { name: /^Robustness check 25% done/ })).toBeVisible();
    expect(useUiStore.getState().toast?.message).toBe('Portfolio leaderboard done');
    // Ended: what an account starts on is read again, and Show goes to the row's board.
    const readAgain = vi.spyOn(client, 'invalidateQueries');
    running = null;
    status = 'done';
    await act(() => client.invalidateQueries({ queryKey: ['leaderboard'] }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Robustness check done');
    });
    expect(readAgain).toHaveBeenCalledWith({ queryKey: ['accounts'] });
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useProfileStore.getState()).toMatchObject({ portfolio: false, profile: 'swing' });
  });
});
