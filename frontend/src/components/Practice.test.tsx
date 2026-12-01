import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { DEFAULT_COSTS } from '../api/backtest.ts';
import type { Strategy } from '../api/strategies.ts';
import { useChartStore } from '../store/chartStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { BacktestPanel } from './BacktestPanel.tsx';
import { PracticeControls } from './PracticeControls.tsx';
import { PracticeResults } from './PracticeResults.tsx';
import { ReplayBar } from './ReplayBar.tsx';

const STRATEGY: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };

const metrics = (total: number, trades: number) => ({
  net_profit: total * 1e5,
  total_return: total,
  cagr: total,
  volatility: null,
  sharpe: 1,
  sortino: null,
  max_drawdown: -0.05,
  max_drawdown_bars: 2,
  calmar: null,
  trades,
  win_rate: 0.5,
  profit_factor: null,
  expectancy: null,
  avg_r: null,
  exposure: 0.5,
});

const trade = {
  side: 'long',
  entry_time: '2024-03-05',
  entry_price: 100,
  exit_time: '2024-03-07',
  exit_price: 103,
  reason: 'end',
  bars: 3,
  pnl: 3000,
  ret: 0.03,
  r_multiple: null,
  mae: -0.01,
  mfe: 0.04,
};

const result = (compared: boolean) => ({
  symbol: 'AAPL',
  interval: '1D',
  bars: 3,
  you: metrics(0.03, 1),
  trades: [trade],
  open_at_end: true,
  unsized: compared ? 0 : 1,
  halt_note: compared
    ? null
    : '1 fill moved by a trading halt to the first price after it (none fills during one)',
  time: ['2024-03-05', '2024-03-06', '2024-03-07'],
  equity: [100_000, 101_000, 103_000],
  buy_and_hold: metrics(0.01, 1),
  buy_and_hold_equity: [100_000, 100_500, 101_000],
  strategy: compared ? metrics(-0.02, 2) : null,
  strategy_equity: compared ? [100_000, 99_000, 98_000] : null,
});

const saved = (id: string) => ({
  id,
  revision: 1,
  session: {
    request: { symbol: 'AAPL', interval: '1D', start: '2024-03-04', cursor: '2024-03-07' },
    saved_at: '2026-11-29T10:00:00+00:00',
    you: metrics(0.03, 1),
    strategy: metrics(-0.02, 2),
    buy_and_hold: metrics(0.01, 1),
    first: '2024-03-04',
    last: '2024-03-07',
  },
});

describe('practice mode', () => {
  beforeEach(() => {
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2024-03-04' });
    usePracticeStore.setState({ session: null, orders: [], stopPct: null, shown: null });
    useStrategyStore.setState({
      profile: 'position',
      current: { source: 'python', name: 'm', revision: 0, strategy: STRATEGY },
      settings: DEFAULT_COSTS,
      run: null,
      sweep: null,
      walk: null,
      luck: null,
      watchlistRun: null,
      screen: null,
      resultsOpen: false,
    });
  });

  it('trades by hand from the bar shown, then compares and keeps the practice', async () => {
    const posted: { path: string; body: Record<string, unknown> }[] = [];
    const sessions: unknown[] = [];
    stubApi({
      '/api/practice/run': (url, init) => {
        const body = JSON.parse(init?.body as string) as Record<string, unknown>;
        posted.push({ path: url.pathname, body });
        return jsonResponse(result(body['compare'] === true));
      },
      '/api/practice/sessions': (url, init) => {
        if (init?.method === 'POST') {
          const body = JSON.parse(init.body as string) as Record<string, unknown>;
          posted.push({ path: url.pathname, body });
          const kept = {
            id: 's1',
            revision: 1,
            session: {
              request: { ...body, compare: true },
              saved_at: '2026-11-29T10:00:00+00:00',
              you: metrics(0.03, 1),
              strategy: metrics(-0.02, 2),
              buy_and_hold: metrics(0.01, 1),
              first: '2024-03-04',
              last: '2024-03-07',
            },
          };
          sessions.push(kept);
          return jsonResponse(kept);
        }
        return jsonResponse(sessions);
      },
    });
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <div role="toolbar" aria-label="Replay">
          <PracticeControls />
        </div>
        <BacktestPanel />
      </>,
    );
    const bar = screen.getByRole('toolbar', { name: 'Replay' });
    await user.click(within(bar).getByRole('button', { name: 'Practice' }));
    expect(usePracticeStore.getState().session).toEqual({
      symbol: 'AAPL',
      interval: '1D',
      start: '2024-03-04',
    });
    const panel = screen.getByRole('region', { name: 'Results panel' });
    expect(
      within(panel)
        .getAllByRole('tab')
        .map((t) => t.textContent),
    ).toEqual(['Practice']);
    // One bar so far: nothing to run, nothing to end.
    expect(panel).toHaveTextContent('Step forward: an order fills at the next bar');
    expect(within(bar).getByRole('button', { name: 'End practice' })).toBeDisabled();

    await user.type(within(bar).getByLabelText('Stop %'), '2');
    await user.click(within(bar).getByRole('button', { name: 'Buy' }));
    useReplayStore.setState({ cursor: '2024-03-07' });
    await user.click(within(bar).getByRole('button', { name: 'Close' }));
    expect(usePracticeStore.getState().orders).toEqual([
      { time: '2024-03-04', action: 'buy', stop_pct: 2 },
      { time: '2024-03-07', action: 'close', stop_pct: null },
    ]);
    await waitFor(() => {
      expect(within(bar).getByLabelText('Your practice')).toHaveTextContent('You 3.00%, long');
    });
    expect(within(bar).getByRole('button', { name: 'Buy' })).toBeDisabled(); // already long
    expect(within(bar).getByRole('button', { name: 'Sell' })).toBeEnabled();
    expect(within(panel).getByRole('alert')).toHaveTextContent('1 order opened nothing: no size');
    expect(panel).toHaveTextContent('The strategy stays hidden until End practice');
    expect(panel).toHaveTextContent(
      'Trading halts: 1 fill moved by a trading halt to the first price after it (none fills during one).',
    );
    const running = within(panel).getByRole('table', { name: 'Practice' });
    expect(within(running).getAllByRole('row')[0]).toHaveTextContent('Net of costsYouBuy & hold');

    await user.click(within(bar).getByRole('button', { name: 'End practice' }));
    await waitFor(() => {
      expect(usePracticeStore.getState().shown).not.toBeNull();
    });
    const kept = posted.find((p) => p.path === '/api/practice/sessions');
    expect(kept?.body).toMatchObject({
      symbol: 'AAPL',
      interval: '1D',
      start: '2024-03-04',
      cursor: '2024-03-07',
      compare: true,
      strategy: STRATEGY,
    });
    const table = await within(panel).findByRole('table', { name: 'Practice' });
    expect(within(table).getAllByRole('row')[0]).toHaveTextContent(
      'Net of costsYouStrategyBuy & hold',
    );
    expect(panel).not.toHaveTextContent('Trading halts:');
    const list = await within(panel).findByRole('table', { name: 'Practice sessions' });
    expect(within(list).getAllByRole('row')[1]).toHaveTextContent(
      'AAPL2024-03-04 to 2024-03-073.00%-2.00%1.00%1',
    );
    expect(usePracticeStore.getState().session).toBeNull();
  });

  it('holds End practice and Delete while their request runs (V5b-4)', async () => {
    let saves = 0;
    let deletes = 0;
    const held: (() => void)[] = [];
    const hold = (response: () => Promise<Response>) =>
      new Promise<Response>((resolve) => {
        held.push(() => {
          void response().then(resolve);
        });
      });
    const kept = {
      id: 's1',
      revision: 1,
      session: {
        request: { symbol: 'AAPL', interval: '1D', start: '2024-03-04', cursor: '2024-03-07' },
        saved_at: '2026-11-29T10:00:00+00:00',
        you: metrics(0.03, 1),
        strategy: metrics(-0.02, 2),
        buy_and_hold: metrics(0.01, 1),
        first: '2024-03-04',
        last: '2024-03-07',
      },
    };
    stubApi({
      '/api/practice/run': () => jsonResponse(result(true)),
      '/api/practice/sessions': (_url, init) => {
        if (init?.method !== 'POST') return jsonResponse(saves > 0 ? [kept] : []);
        saves += 1;
        return hold(() => jsonResponse(kept));
      },
      '/api/practice/sessions/s1': () => {
        deletes += 1;
        return hold(() => Promise.resolve(new Response(null, { status: 204 })));
      },
    });
    usePracticeStore.setState({
      session: { symbol: 'AAPL', interval: '1D', start: '2024-03-04' },
      orders: [{ time: '2024-03-04', action: 'buy', stop_pct: null }],
    });
    useReplayStore.setState({ cursor: '2024-03-07' });
    const user = userEvent.setup();
    renderWithQuery(
      <>
        <PracticeControls />
        <BacktestPanel />
      </>,
    );
    const end = screen.getByRole('button', { name: 'End practice' });
    await user.click(end);
    expect(end).toBeDisabled();
    await user.click(end);
    expect(saves).toBe(1);
    held.shift()?.();
    const list = await screen.findByRole('table', { name: 'Practice sessions' });
    const remove = within(list).getByRole('button', { name: 'Delete' });
    await user.click(remove);
    await user.click(screen.getByRole('button', { name: 'Delete session' }));
    expect(remove).toBeDisabled();
    await user.click(remove);
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(deletes).toBe(1);
  });

  it('keeps each Delete held while its own request runs', async () => {
    const never = () => new Promise<Response>(() => undefined);
    stubApi({
      '/api/practice/sessions': () => jsonResponse([saved('s1'), saved('s2')]),
      '/api/practice/sessions/s1': never,
      '/api/practice/sessions/s2': never,
    });
    const user = userEvent.setup();
    renderWithQuery(<PracticeResults height={400} zone="UTC" />);
    const list = await screen.findByRole('table', { name: 'Practice sessions' });
    const buttons = within(list).getAllByRole('button', { name: 'Delete' });
    for (const button of buttons) {
      await user.click(button);
      await user.click(screen.getByRole('button', { name: 'Delete session' }));
    }
    expect(buttons).toHaveLength(2);
    for (const button of buttons) expect(button).toBeDisabled();
  });

  it('asks before it deletes a session, naming it (V6-6)', async () => {
    let deletes = 0;
    stubApi({
      '/api/practice/sessions': () => jsonResponse([saved('s1')]),
      '/api/practice/sessions/s1': () => {
        deletes += 1;
        return Promise.resolve(new Response(null, { status: 204 }));
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<PracticeResults height={400} zone="UTC" />);
    const list = await screen.findByRole('table', { name: 'Practice sessions' });
    await user.click(within(list).getByRole('button', { name: 'Delete' }));
    const ask = screen.getByRole('alertdialog', { name: 'Delete practice session' });
    expect(ask).toHaveTextContent('AAPL · 1D, 2024-03-04 to 2024-03-07');
    await user.click(within(ask).getByRole('button', { name: 'Cancel' }));
    expect(deletes).toBe(0);
    await user.click(within(list).getByRole('button', { name: 'Delete' }));
    await user.click(screen.getByRole('button', { name: 'Delete session' }));
    // The Delete button is held while its request runs: the focus goes to the list, not the page.
    expect(list).toHaveFocus();
    await waitFor(() => {
      expect(deletes).toBe(1);
    });
  });

  it('ends with its replay, and hides the jumps while it runs', () => {
    stubApi({});
    usePracticeStore.getState().begin({ symbol: 'AAPL', interval: '1D', start: '2024-03-04' });
    const bars = ['2024-03-01', '2024-03-04'].map((time) => ({
      time,
      open: 1,
      high: 1,
      low: 1,
      close: 1,
      volume: 0,
    }));
    renderWithQuery(<ReplayBar bars={bars} cursorIndex={1} onStep={() => undefined} />);
    expect(screen.queryByRole('button', { name: 'Go to the last bar' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Start at a random bar' })).not.toBeInTheDocument();
    useReplayStore.getState().exit();
    expect(usePracticeStore.getState().session).toBeNull();
  });

  it('needs a strategy in the tab', () => {
    stubApi({});
    useStrategyStore.setState({ current: null });
    renderWithQuery(<PracticeControls />);
    expect(screen.getByRole('button', { name: 'Practice' })).toBeDisabled();
  });

  it('follows a replay of the backtest to its bar', async () => {
    const asked: Record<string, unknown>[] = [];
    const backtest = {
      symbol: 'AAPL',
      interval: '1D',
      bars: 2,
      max_trades: 10,
      reversal_window: 20,
      strategy: metrics(0.01, 0),
      buy_and_hold: metrics(0.02, 1),
      hindsight: { net_profit: 0, total_return: 0, cagr: null },
      decisions: {
        skipped_by_cap: 0,
        unsized: 0,
        conflicts: 0,
        conflict_long: 0,
        conflict_short: 0,
        conflict_none: 0,
        opposite: 0,
        reversed: 0,
        closed: 0,
        held: 0,
        scores: {},
      },
      open_at_end: false,
      sides: { all: {}, long: {}, short: {} },
      months: [],
      trades: [],
      time: ['2024-03-04', '2024-03-05'],
      equity: [100_000, 101_000],
      buy_and_hold_equity: [100_000, 102_000],
    };
    stubApi({
      '/api/backtest': (_url, init) => {
        asked.push(JSON.parse(init?.body as string) as Record<string, unknown>);
        return jsonResponse(backtest);
      },
    });
    const query = {
      symbol: 'AAPL',
      interval: null,
      strategy: STRATEGY,
      settings: DEFAULT_COSTS,
      start: null,
      until: null,
    };
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2024-03-05' });
    useStrategyStore.getState().showRun({ query, split: null });
    renderWithQuery(<BacktestPanel />);
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({ cursor: '2024-03-05' });
    });
    expect(asked[0]).not.toHaveProperty('cursor'); // the whole run first: its symbol and bars
    expect(await screen.findByText(/to the replay’s bar/)).toBeInTheDocument();
  });
});
