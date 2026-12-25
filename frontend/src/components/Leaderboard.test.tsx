import { screen, waitFor, within } from '@testing-library/react';
import { CALCULATIONS_DEFAULTS, calcOf, DEFAULT_CALC } from '../store/calcSettings.ts';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import type { Leaderboard as Board, LeaderboardRow } from '../api/leaderboard.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { captureDownloads } from '../test/downloads.ts';
import { Leaderboard } from './Leaderboard.tsx';
import { nextVersion } from './leaderboardText.ts';

/** The rows of a table's body, its own (not a nested table's): a row's detail is one (UX6). */
const bodyRows = (table: HTMLElement) =>
  Array.from((table as HTMLTableElement).tBodies[0]?.rows ?? []);

const metrics = (sharpe: number, cagr: number, trades: number) => ({
  net_profit: 0,
  total_return: cagr,
  cagr,
  volatility: 0.1,
  sharpe,
  sortino: null,
  max_drawdown: -0.2,
  max_drawdown_bars: 5,
  calmar: null,
  trades,
  win_rate: null,
  profit_factor: null,
  expectancy: null,
  avg_r: null,
  exposure: 0.5,
});

const DEFAULTS: Board['defaults'] = {
  symbols: ['SPY', 'QQQ'],
  settings: {
    capital: 100_000,
    cost_pct: 0.05,
    per_unit: 0,
    per_fill: 0,
    slippage_bps: 1,
    slippage_range_pct: 0,
    borrow_pct: 1,
    spread: 'off',
    auction_fills: false,
    decide_after: 5,
    reversal_window: null,
    calc: DEFAULT_CALC,
  },
  in_sample_years: 10,
  out_of_sample_years: 3,
  short_only: false,
  holdout_pct: 30,
  min_trades: 30,
  family: { q: 0.1, method: 'bh', alpha: 0.05, block_days: 21, draws: 1000, seed: 0 },
  role: 'beat',
  risk_fall_pct: 50,
};
/** What Run sends: the choices with Settings › Calculations' rate, paid on idle cash (BT1). */
const RAN: Board['defaults'] = {
  ...DEFAULTS,
  settings: { ...DEFAULTS.settings, calc: calcOf(CALCULATIONS_DEFAULTS) },
};

const row = (family: string, rank: number | null, extra: Partial<LeaderboardRow> = {}) =>
  ({
    family,
    side: 'long',
    name: `${family}, long only`,
    description: `${family} rules`,
    axes: ['SMA, weeks'],
    values: [40],
    windows: [{ first: '2010-01-04', last: '2012-12-31', values: [40], symbols: 2 }],
    symbols: [
      {
        symbol: 'SPY',
        note: null,
        first: '2010-01-04',
        last: '2016-12-30',
        strategy: metrics(1.2, 0.09, 20),
        buy_and_hold: metrics(0.8, 0.07, 1),
        beat: true,
        deflated_sharpe: 0.97,
        trials: 120,
      },
    ],
    median_dsr: rank === null ? 0.1 : 0.97,
    median_sharpe: 1.2,
    beat: 2,
    scored: 2,
    trades: rank === null ? 12 : 40,
    worst_drawdown: -0.2,
    median_return: 0.09,
    median_hold_return: 0.07,
    note: rank === null ? 'Not enough trades: 12 out of sample (30 needed)' : null,
    holdout:
      rank === 1
        ? {
            first: '2017-01-03',
            symbols: [],
            beat: 1,
            trades: 8,
            median_return: 0.11,
            median_hold_return: 0.1,
          }
        : null,
    rank,
    ...extra,
  }) as LeaderboardRow;

const SECTORS: Board['sectors'] = [
  { sector: 'Information Technology', stocks: ['AAPL', 'NVDA', 'MSFT'], on_board: 0 },
  { sector: 'Financials', stocks: ['JPM'], on_board: 0 },
  { sector: 'No sector', stocks: [], on_board: 2 },
];

const board = (run: Board['run'], saved: string[] = []): Board => ({
  profile: 'long_term',
  fallen: {},
  families: [
    {
      id: 'weekly_trend',
      name: 'Weekly trend',
      description: '',
      axes: [],
      points: 11,
      claude: false,
      research: false,
    },
  ],
  defaults: DEFAULTS,
  run,
  sectors: SECTORS,
  diversified: ['SPY', 'TLT', 'GLD'],
  saved,
});

const done = (): NonNullable<Board['run']> => ({
  config: RAN,
  until: '2026-11-28',
  holdout: '2017-01-03',
  status: 'done',
  error: null,
  skipped: { NOPE: 'Unknown symbol' },
  done: 48,
  total: 48,
  rows: [row('weekly_trend', 1), row('weekly_cross', null)],
});

beforeEach(() => {
  useStrategyStore.setState({ profile: 'long_term', current: null });
  useProfileStore.setState({ profile: 'long_term' });
});

describe('Leaderboard', () => {
  it('runs a profile in the background, shows its progress, then the ranked rows', async () => {
    const user = userEvent.setup();
    let state: Board = board(null);
    let sent: unknown = null;
    let polls = 0;
    stubApi({
      '/api/leaderboard/long_term': () => {
        polls += 1;
        if (state.run?.status === 'running' && polls > 2) state = board(done());
        return jsonResponse(state);
      },
      '/api/leaderboard/long_term/run': (_url, init) => {
        sent = JSON.parse(init?.body as string);
        state = {
          ...board({ ...done(), status: 'running', done: 12, rows: [] }),
          running: 'long_term',
        };
        return jsonResponse(state.run);
      },
    });
    renderWithQuery(<Leaderboard />);
    expect(await screen.findByText(/Weekly trend \(11 points\)/)).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Long-term' })).toBeChecked();
    expect(screen.getByLabelText('Symbols')).toHaveValue('SPY, QQQ');
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(sent).toEqual(RAN);
    expect(await screen.findByText('12 of 48 windows walked')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Stop' })).toBeInTheDocument();
    const table = await screen.findByRole('table', { name: 'Leaderboard rows' }, { timeout: 6000 });
    // The top row is open: its detail is the row under it (UX6), then the second row.
    const [first, detail, second] = bodyRows(table);
    expect(first).toHaveTextContent('weekly_trend, long only');
    expect(first).toHaveTextContent('0.97');
    expect(detail).toHaveTextContent('Save as v1');
    expect(second).toHaveTextContent('Not enough trades');
    // The top row is shown in full: its holdout and its symbols.
    expect(screen.getByLabelText('Holdout of weekly_trend, long only')).toHaveTextContent(
      'Holdout from 03/01/2017: beat buy-and-hold on 1 of 0',
    );
    const symbols = screen.getByRole('table', { name: 'Symbols of weekly_trend, long only' });
    expect(symbols.parentElement).toHaveAttribute('tabindex', '0'); // scrolls from the keyboard
    expect(within(symbols).getAllByRole('row')[1]).toHaveTextContent('SPY0.979.00%7.00%20');
    expect(screen.getByText(/Not loaded: NOPE \(Unknown symbol\)/)).toBeInTheDocument();
    expect(screen.getByText(/the holdout from 03\/01\/2017 is seen only/)).toBeInTheDocument();
  }, 10_000);

  it('holds the run on a number it refused (BT6)', async () => {
    const user = userEvent.setup();
    const asked: string[] = [];
    stubApi({
      '/api/leaderboard/long_term': () => jsonResponse(board(null)),
      '/api/leaderboard/long_term/run': () => {
        asked.push('run');
        return jsonResponse(done());
      },
    });
    renderWithQuery(<Leaderboard />);
    const run = await screen.findByRole('button', { name: 'Run' });
    const slippage = screen.getByLabelText('Slippage, bps');
    await user.clear(slippage);
    await user.type(slippage, '-5');
    await user.click(run);
    expect(slippage).toHaveFocus();
    expect(asked).toEqual([]);
    await user.click(screen.getByRole('button', { name: 'Defaults' }));
    await user.click(run);
    await waitFor(() => {
      expect(asked).toEqual(['run']);
    });
  });

  it('judges a row by its account and the role chosen before the run (BT1)', async () => {
    const user = userEvent.setup();
    const account = (cagr: number, drawdown: number) => ({
      strategy: { ...metrics(1.1, cagr, 40), max_drawdown: drawdown },
      buy_and_hold: { ...metrics(0.7, 0.1, 2), max_drawdown: -0.5 },
      after_tax: cagr * 0.75,
      hold_after_tax: 0.08,
    });
    const top = row('weekly_trend', 1);
    if (top.holdout == null) throw new Error('no holdout');
    const rows = [
      {
        ...top,
        account: account(0.08, -0.2),
        passes: true,
        holdout: { ...top.holdout, account: account(0.06, -0.3), passes: false },
      },
      row('weekly_cross', 2, { account: account(0.05, -0.4), passes: false }),
    ];
    const sent: Record<string, unknown>[] = [];
    stubApi({
      '/api/leaderboard/long_term': () =>
        jsonResponse(board({ ...done(), config: { ...RAN, role: 'risk' }, rows })),
      '/api/leaderboard/long_term/run': (_url, init) => {
        sent.push(JSON.parse(init?.body as string) as Record<string, unknown>);
        return jsonResponse(done());
      },
      '/api/leaderboard/long_term/passport': (_url, init) => {
        sent.push(JSON.parse(init?.body as string) as Record<string, unknown>);
        return jsonResponse({ status: 'running' });
      },
    });
    renderWithQuery(<Leaderboard />);
    const table = await screen.findByRole('table', { name: 'Leaderboard rows' });
    // BT3: the open row's robustness check, with Settings › Calculations' share.
    await user.click(screen.getByRole('button', { name: 'Check robustness' }));
    expect(sent.splice(0)).toEqual([{ family: 'weekly_trend', side: 'long', keep_pct: 50 }]);
    expect(within(table).getByRole('columnheader', { name: 'Passes' })).toBeInTheDocument();
    const [first, , second] = bodyRows(table);
    expect(first).toHaveTextContent('0.97Yes40');
    expect(second).toHaveTextContent('0.97No40');
    expect(
      screen.getByText(
        'Cuts risk, on one account of all its symbols? Out of sample: Yes. On the holdout: No.',
      ),
    ).toBeInTheDocument();
    const one = screen.getByRole('table', { name: 'Account of weekly_trend, long only' });
    expect(
      within(one)
        .getAllByRole('row')
        .slice(2)
        .map((r) => r.textContent),
    ).toEqual([
      'Return a year8.00%10.00%6.00%10.00%',
      'After tax6.00%8.00%4.50%8.00%',
      'Sharpe1.100.701.100.70',
      'Deepest fall−20.00%−50.00%−30.00%−50.00%',
    ]);
    // The role is the run's; another one is another run, asked with the threshold of Settings.
    const role = screen.getByLabelText('What the models are for');
    expect(role).toHaveValue('risk');
    expect(screen.getByText(/falls at most 50% as far/)).toBeInTheDocument();
    await user.selectOptions(role, 'beat');
    expect(screen.getByText(/returns more than holding a year/)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Fill with a ready list'), 'Diversified ETFs');
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(sent).toEqual([{ ...RAN, symbols: ['SPY', 'TLT', 'GLD'] }]);
  });

  it('a run from before the roles reads as it did, and Run judges by a role (BT1)', async () => {
    stubApi({
      '/api/leaderboard/long_term': () =>
        jsonResponse(board({ ...done(), config: { ...DEFAULTS, role: null } })),
    });
    renderWithQuery(<Leaderboard />);
    const table = await screen.findByRole('table', { name: 'Leaderboard rows' });
    expect(within(table).getByRole('columnheader', { name: 'Beat' })).toBeInTheDocument();
    expect(bodyRows(table)[0]).toHaveTextContent('0.972/240');
    expect(screen.queryByRole('table', { name: /^Account of/ })).not.toBeInTheDocument();
    expect(screen.getByLabelText('What the models are for')).toHaveValue('beat');
    expect(screen.getByText(/replaces this profile's last run/)).toBeInTheDocument();
  });

  it("reads the rows on a sector and fills the symbols with a sector's stocks", async () => {
    const user = userEvent.setup();
    const asked: (string | null)[] = [];
    const sectors: Board['sectors'] = [
      { sector: 'Information Technology', stocks: ['AAPL', 'NVDA', 'MSFT'], on_board: 1 },
      { sector: 'Financials', stocks: ['JPM'], on_board: 0 },
      { sector: 'No sector', stocks: [], on_board: 1 },
    ];
    let sent: unknown = null;
    stubApi({
      '/api/leaderboard/long_term': (url) => {
        const sector = url.searchParams.get('sector');
        asked.push(sector);
        const rows =
          sector === null
            ? done().rows
            : [row('weekly_trend', 1, { beat: 1, scored: 1, median_dsr: 0.5, trades: 20 })];
        return jsonResponse({ ...board({ ...done(), rows }), sectors });
      },
      '/api/leaderboard/long_term/run': (_url, init) => {
        sent = JSON.parse(init?.body as string);
        return jsonResponse(done());
      },
    });
    renderWithQuery(<Leaderboard />);
    const table = await screen.findByRole('table', { name: 'Leaderboard rows' });
    // Two rows, the top one open under itself (UX6).
    expect(bodyRows(table)).toHaveLength(3);
    // Only the sectors some of the run's symbols are in can be read.
    const read = screen.getByLabelText('Read the rows on');
    expect(
      within(read)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(["All the run's symbols", 'Information Technology (1 of 2)', 'No sector (1 of 2)']);
    await user.selectOptions(read, 'Information Technology');
    await waitFor(() => {
      expect(bodyRows(table)).toHaveLength(2); // the row and its detail
    });
    expect(asked.at(-1)).toBe('Information Technology');
    expect(bodyRows(table)[0]).toHaveTextContent('0.501/120');
    // The file holds the rows as read on the sector, named by it (LP10).
    const files = captureDownloads();
    await user.click(screen.getByRole('button', { name: 'Download CSV: leaderboard' }));
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(
        /^leaderboard_long_term_Information-Technology_\d{4}-\d{2}-\d{2}\.csv$/,
      ),
    ]);
    const lines = (await files.text(0)).split('\r\n');
    expect(lines[0]).toBe(
      'rank,family,side,name,median_dsr,median_sharpe,beat,scored,trades,worst_drawdown,median_return,median_hold_return,survives,tested,note',
    );
    expect(lines.slice(1, -1)).toHaveLength(1);
    expect(lines[1]).toMatch(/^1,weekly_trend,.*,0\.5,/);
    expect(
      screen.getByText(/Nothing ran again: each model's numbers were chosen on all 2/),
    ).toBeInTheDocument();

    // The fill only edits the list: the run starts when Run is clicked.
    const fill = screen.getByLabelText('Fill with a ready list');
    expect(
      within(fill)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual([
      'Choose a list…',
      'Diversified ETFs (3)',
      'Information Technology (3)',
      'Financials (1)',
    ]);
    await user.selectOptions(fill, 'Information Technology');
    expect(screen.getByLabelText('Symbols')).toHaveValue('AAPL, NVDA, MSFT');
    expect(sent).toBeNull();
    expect(screen.getByText(/replaces this profile's last run/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(sent).toEqual({ ...RAN, symbols: ['AAPL', 'NVDA', 'MSFT'] });
  });

  it('goes back to all the symbols when a new run has none in the sector read', async () => {
    const user = userEvent.setup();
    const asked: (string | null)[] = [];
    let sectors: Board['sectors'] = [
      { sector: 'Information Technology', stocks: ['AAPL'], on_board: 1 },
      { sector: 'No sector', stocks: [], on_board: 1 },
    ];
    stubApi({
      '/api/leaderboard/long_term': (url) => {
        asked.push(url.searchParams.get('sector'));
        return jsonResponse({ ...board(done()), sectors });
      },
      '/api/leaderboard/long_term/run': () => {
        // The new run's symbols are all in one sector: nothing to choose between.
        sectors = [{ sector: 'Financials', stocks: ['JPM'], on_board: 2 }];
        return jsonResponse(done());
      },
    });
    renderWithQuery(<Leaderboard />);
    await user.selectOptions(await screen.findByLabelText('Read the rows on'), 'No sector');
    expect(await screen.findByText(/Read on the run's symbols in No sector only/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await waitFor(() => {
      expect(screen.queryByLabelText('Read the rows on')).toBeNull();
    });
    await waitFor(() => {
      expect(asked.at(-1)).toBeNull();
    });
    expect(screen.queryByText(/Read on the run's symbols/)).toBeNull();
    expect(screen.getByRole('table', { name: 'Leaderboard rows' })).toBeVisible();
  });

  it('saves a row as the next version and opens it in the tab', async () => {
    const user = userEvent.setup();
    let saved: string[] = [];
    let body: unknown = null;
    stubApi({
      '/api/leaderboard/long_term': () => jsonResponse(board(done(), saved)),
      '/api/leaderboard/long_term/save': (_url, init) => {
        body = JSON.parse(init?.body as string);
        saved = ['Long-term — v1'];
        return jsonResponse({ name: 'Long-term — v1', row: row('weekly_trend', 1) });
      },
      [`/api/strategies/${encodeURIComponent('Long-term — v1')}`]: {
        body: {
          name: 'Long-term — v1',
          revision: 1,
          updated_at: '',
          strategy: {
            kind: 'rules',
            profile: 'long_term',
            description: 'saved',
            indicators: [],
            long: { entry: [], exit: [] },
            short: { entry: [], exit: [] },
            filters: [],
          },
        },
      },
    });
    renderWithQuery(<Leaderboard />);
    const [first] = await screen.findAllByRole('button', { name: 'Save as v1' });
    if (first === undefined) throw new Error('no Save button');
    await user.click(first);
    expect(body).toEqual({ family: 'weekly_trend', side: 'long' });
    expect(await screen.findByText(/Saved as “Long-term — v1”/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Open in the tab' }));
    await waitFor(() => {
      expect(useStrategyStore.getState().current?.name).toBe('Long-term — v1');
    });
    expect(useStrategyStore.getState().current?.source).toBe('saved');
    expect(await screen.findByRole('button', { name: 'Save as v2' })).toBeInTheDocument();
  });

  it('after Save: its recommendations, and Start an account only on a model with an edge (UX6)', async () => {
    const user = userEvent.setup();
    const name = 'Long-term — v1 · long only (does not beat buy-and-hold)';
    stubApi({
      '/api/leaderboard/long_term': () => jsonResponse(board(done())),
      '/api/leaderboard/long_term/save': () => jsonResponse({ name, row: row('weekly_trend', 1) }),
      '/api/accounts/models/long_term': () => jsonResponse([{ name, edge: false, side: 'long' }]),
      '/api/accounts': () => jsonResponse([]),
    });
    renderWithQuery(<Leaderboard />);
    const [first] = await screen.findAllByRole('button', { name: 'Save as v1' });
    if (first === undefined) throw new Error('no Save button');
    await user.click(first);
    const start = await screen.findByRole('button', { name: 'Start an account' });
    await waitFor(() => {
      expect(start).toHaveAccessibleDescription(
        'It does not beat buy-and-hold: no account starts on it.',
      );
    });
    expect(start).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'See its recommendations' }));
    expect(useUiStore.getState().view).toBe('agents');
    expect(useUiStore.getState().agentsGo).toMatchObject({ tab: 'recommendations', model: name });
    expect(useProfileStore.getState().profile).toBe('long_term');
  });

  it('drops a saved model that arrives after a later one (V5b-3)', async () => {
    const user = userEvent.setup();
    let release: (() => void) | undefined;
    const model = (name: string) =>
      jsonResponse({
        name,
        revision: 1,
        updated_at: '',
        strategy: {
          kind: 'rules',
          profile: 'long_term',
          description: '',
          indicators: [],
          long: { entry: [], exit: [] },
          short: { entry: [], exit: [] },
          filters: [],
        },
      });
    stubApi({
      '/api/leaderboard/long_term': () => jsonResponse(board(done(), ['A', 'B'])),
      '/api/strategies/A': () =>
        new Promise<Response>((resolve) => {
          release = () => {
            void model('A').then(resolve);
          };
        }),
      '/api/strategies/B': () => model('B'),
    });
    renderWithQuery(<Leaderboard />);
    await user.click(await screen.findByRole('button', { name: 'A' }));
    await user.click(screen.getByRole('button', { name: 'B' }));
    await waitFor(() => {
      expect(useStrategyStore.getState().current?.name).toBe('B');
    });
    release?.();
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(useStrategyStore.getState().current?.name).toBe('B');
  });

  it('shows a row’s symbols, resumes a stopped run and says when a profile has no families', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/leaderboard/long_term': () => jsonResponse(board({ ...done(), status: 'stopped' })),
      '/api/leaderboard/swing': () => jsonResponse({ ...board(null), families: [] }),
    });
    renderWithQuery(<Leaderboard />);
    expect(await screen.findByRole('button', { name: 'Resume' })).toBeInTheDocument();
    expect(screen.getByText(/Stopped: Resume with the same choices/)).toBeInTheDocument();
    expect(screen.getByLabelText('Details of weekly_trend, long only')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'weekly_cross, long only' }));
    const detail = screen.getByLabelText('Details of weekly_cross, long only');
    expect(detail).toHaveTextContent('The last window chose SMA, weeks 40.');
    expect(detail).toHaveTextContent('worst drawdown −20.00%');
    expect(within(detail).getByRole('row', { name: /SPY/ })).toHaveAttribute(
      'title',
      'Out of sample 04/01/2010 to 30/12/2016, 120 trials',
    );
    // Other choices: a new run, not a resume.
    const field = screen.getByLabelText('In sample, years');
    await user.clear(field);
    await user.type(field, '8');
    await user.tab();
    expect(screen.getByRole('button', { name: 'Run' })).toBeInTheDocument();
    await user.click(screen.getByRole('radio', { name: 'Swing' }));
    expect(await screen.findByText('No families for this profile yet.')).toBeInTheDocument();
  });
});

describe('nextVersion', () => {
  it('is one more than the highest saved version, gaps and marks included', () => {
    expect(nextVersion([])).toBe(1);
    expect(nextVersion(['Long-term — v3 (does not beat buy-and-hold)', 'Long-term — v1'])).toBe(4);
  });
});

describe('LeaderboardClaude', () => {
  it("asks Claude for families, shows the cost, and removes one of Claude's with a reason", async () => {
    const user = userEvent.setup();
    let families: Board['families'] = board(done()).families;
    let asked: unknown = null;
    let removed = '';
    stubApi({
      '/api/assistant': {
        body: { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Opus 5.5' }] },
      },
      '/api/leaderboard/long_term': () => jsonResponse({ ...board(done()), families }),
      '/api/leaderboard/long_term/propose': (_url, init) => {
        asked = JSON.parse(init?.body as string);
        families = [
          ...families,
          {
            id: 'claude_ab12',
            name: 'Above the EMA',
            description: 'Long while the close is above the EMA 30.',
            axes: [],
            points: 5,
            claude: true,
            research: false,
          },
        ];
        return jsonResponse({
          families: families.slice(-1),
          usage: {
            model: 'claude-opus-5-5',
            calls: 1,
            input_tokens: 100,
            output_tokens: 50,
            cache_read_tokens: 0,
            cache_write_tokens: 0,
            cost_usd: 0.01,
          },
        });
      },
      '/api/leaderboard/long_term/families/claude_ab12': (url, init) => {
        removed = `${init?.method ?? ''} ${url.searchParams.get('reason') ?? ''}`;
        families = families.filter((fam) => !fam.claude);
        return Promise.resolve(new Response(null, { status: 204 }));
      },
    });
    renderWithQuery(<Leaderboard />);
    const ask = await screen.findByRole('button', { name: 'Ask Claude for families' });
    await user.type(screen.getByLabelText('Looking for (optional)'), 'a calm trend');
    await user.click(ask);
    expect(asked).toMatchObject({ count: 2, goal: 'a calm trend', model: 'claude-opus-5-5' });
    const mine = await screen.findByText(/Above the EMA \(Claude, 5 points\)/);
    expect(
      screen.getByText(/100 in · 50 out · 0 from cache · about \$0.01 · Opus 5.5/),
    ).toBeInTheDocument();
    await user.click(within(mine).getByRole('button', { name: 'Remove' }));
    const remove = screen.getByRole('button', { name: 'Remove the family' });
    expect(remove).toBeDisabled(); // a reason is asked (BT4)
    await user.type(screen.getByLabelText(/^Why, in your words/), 'too close & late');
    await user.click(remove);
    expect(removed).toBe('DELETE too close & late');
    await waitFor(() => {
      expect(screen.queryByText(/Above the EMA/)).not.toBeInTheDocument();
    });
  });

  it("marks the research agent's family and a rule that fell before (BT4)", async () => {
    const found = {
      id: 'research_p1',
      name: 'RSI(14) below 30, 10 days',
      description: 'The agent had already seen these days.',
      axes: [],
      points: 3,
      claude: false,
      research: true,
    };
    const run = { ...done(), rows: [row('weekly_trend', 1), row('research_p1', 2)] };
    stubApi({
      '/api/leaderboard/long_term': () =>
        jsonResponse({
          ...board(run),
          families: [...board(run).families, found],
          fallen: {
            'weekly_trend:long': {
              board: 'long_term',
              name: 'Weekly trend',
              side: 'long',
              role: 'beat',
              stage: 'robustness',
              why: 'Failed: double costs',
              at: '2026-11-02T10:00:00Z',
              tries: 3,
              passed: null,
            },
          },
        }),
    });
    renderWithQuery(<Leaderboard />);
    expect(
      await screen.findByText(/RSI\(14\) below 30, 10 days \(Research agent, 3 points\)/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/below 30, 10 days \(3 points\)/)).not.toBeInTheDocument();
    const rows = within(screen.getByRole('table', { name: 'Leaderboard rows' }));
    expect(rows.getByRole('rowheader', { name: /^weekly_trend/ })).toHaveTextContent(
      /Fell before: robustness check, 02\/11\/2026, tried in 3 runs$/,
    );
    expect(rows.getByRole('rowheader', { name: /^research_p1/ })).toHaveTextContent(
      /it had already seen these days/,
    );
  });

  it('offers no Claude without a key (the tab says it once), and notes the backfill on Day', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/leaderboard/long_term': () => jsonResponse(board(null)),
      '/api/leaderboard/day': () => jsonResponse({ ...board(null), profile: 'day' }),
    });
    renderWithQuery(<Leaderboard />);
    await screen.findByRole('button', { name: 'Run' });
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Ask Claude for families' })).toBeNull();
    });
    expect(screen.queryByRole('link', { name: 'backfill them first' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('radio', { name: 'Day' }));
    // A link to the guide's backfill, not a script's command line (UX8, V-16).
    expect(await screen.findByRole('link', { name: 'backfill them first' })).toBeInTheDocument();
    expect(screen.queryByText(/collect-intraday/)).not.toBeInTheDocument();
  });
});

describe('Leaderboard while another profile runs', () => {
  it('holds its buttons and says which one runs', async () => {
    stubApi({
      '/api/assistant': {
        body: { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Opus 5.5' }] },
      },
      '/api/leaderboard/long_term': () => jsonResponse({ ...board(done()), running: 'day' }),
    });
    renderWithQuery(<Leaderboard />);
    expect(await screen.findByText(/The day leaderboard is running/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Run' })).toBeDisabled();
    // It is stopped where it runs: here Stop would stop nothing.
    expect(screen.queryByRole('button', { name: 'Stop' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ask Claude for families' })).toBeDisabled();
    expect(screen.getByRole('button', { name: /^Save as v/ })).toBeDisabled();
  });
});
