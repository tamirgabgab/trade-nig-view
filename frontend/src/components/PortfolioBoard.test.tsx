import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import type { Passport } from '../api/leaderboard.ts';
import type { TrendBoard, TrendRow, TrendRun } from '../api/trendPortfolio.ts';
import { CALCULATIONS_DEFAULTS, interestOf } from '../store/calcSettings.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { trendPortfolio } from './csvTables.ts';
import { Leaderboard } from './Leaderboard.tsx';
import { pointText, timesIn, timeText } from './trendText.ts';

const metrics = (sharpe: number, cagr: number, fall: number) => ({
  sharpe,
  cagr,
  max_drawdown: fall,
});

const DEFAULTS: TrendBoard['defaults'] = {
  symbols: ['SPY', 'IEF', 'GLD'],
  times: [5, 21, 63, 252],
  together: 4,
  rhythms: ['week', 'month'],
  cost_pct: 0.05,
  slippage_bps: 1,
  in_sample_years: 5,
  out_of_sample_years: 1,
  holdout_pct: 30,
  role: 'risk',
  risk_fall_pct: 50,
  calc: interestOf(CALCULATIONS_DEFAULTS),
};

const PASSPORT: Passport = {
  made: '2026-12-25',
  keep_pct: 50,
  sharpe: 0.65,
  tests: [
    { id: 'costs', passed: true, runs: 1, kept: 0.96, worst: 0.96, roles: 1 },
    { id: 'late', passed: false, runs: 1, kept: 0.4, worst: 0.4, roles: 0 },
    { id: 'numbers', passed: true, runs: 12, kept: 0.98, worst: -0.2, roles: 11 },
    { id: 'start', passed: true, runs: 3, kept: 0.93, worst: 0.93, roles: 3 },
    { id: 'best_part', passed: true, runs: 1, kept: 0.79, worst: 0.79, roles: 1 },
    { id: 'shuffled', passed: null, runs: 0, why: 'On daily bars only' },
  ],
};

const row = (way: TrendRow['way'], extra: Partial<TrendRow> = {}) =>
  ({
    way,
    name: { fixed: 'Fixed: 1, 3, 6 and 12 months, every month', search: 'Search: x', average: 'A' }[
      way
    ],
    model: [{ times: [21, 63], rhythm: 'month' }],
    windows:
      way === 'search'
        ? [
            {
              first: '2010-01-04',
              last: '2010-12-31',
              choice: { times: [5, 252], rhythm: 'week' },
            },
          ]
        : [],
    account: {
      strategy: metrics(0.65, 0.06, -0.07),
      buy_and_hold: metrics(0.4, 0.07, -0.42),
      after_tax: 0.05,
      hold_after_tax: 0.06,
    },
    passes: true,
    invested: 0.55,
    turnover: 1.5,
    rebalances: 120,
    trials: 1,
    deflated_sharpe: 0.99,
    decided: '2016-09-30',
    shares: [
      { symbol: 'IEF', score: 0.75, base: 0.5, share: 0.375 },
      { symbol: 'SPY', score: 1, base: 0.2, share: 0.2 },
    ],
    holdout: null,
    passport: null,
    rank: 1,
    ...extra,
  }) as TrendRow;

const RUN = {
  config: DEFAULTS,
  until: '2026-12-24',
  status: 'done',
  error: null,
  skipped: {},
  done: 8,
  total: 8,
  rows: [row('fixed'), row('search', { rank: 2, passport: PASSPORT, passes: false })],
  points: 28,
  first: '2010-01-04',
  last: '2016-09-30',
  holdout: '2016-10-03',
  symbols: DEFAULTS.symbols,
  left_out: 0,
  sixty_forty: metrics(0.9, 0.07, -0.3),
} as unknown as TrendRun;

const board = (extra: Partial<TrendBoard> = {}): TrendBoard => ({
  defaults: DEFAULTS,
  run: RUN,
  running: null,
  passport: null,
  fallen: {},
  ...extra,
});

describe('PortfolioBoard (BT2)', () => {
  const sent: { url: string; body: unknown }[] = [];
  let answer = board();
  beforeEach(() => {
    sent.length = 0;
    answer = board();
    useProfileStore.setState({ profile: 'position', portfolio: false });
    const post = (url: string) => (_: URL, init: RequestInit | undefined) => {
      sent.push({ url, body: JSON.parse(init?.body as string) });
      return jsonResponse({ status: 'running' });
    };
    stubApi({
      '/api/trend-portfolio': () => jsonResponse(answer),
      '/api/trend-portfolio/run': post('run'),
      '/api/trend-portfolio/passport': post('passport'),
      '/api/passport/stop': post('stop'),
      '/api/accounts/trend': (_, init) => {
        sent.push({ url: 'account', body: JSON.parse(init?.body as string) });
        return jsonResponse({ id: 'a1' });
      },
      '/api/leaderboard/position': () =>
        jsonResponse({ families: [], run: null, running: null, saved: [], sectors: [] }),
    });
  });

  const opened = async () => {
    const user = userEvent.setup();
    renderWithQuery(<Leaderboard />);
    await user.click(screen.getByRole('radio', { name: 'Portfolio' }));
    await screen.findByRole('table', { name: 'Portfolio rows' });
    return user;
  };

  it('is the fifth choice of the Leaderboard; a profile goes back to its own board', async () => {
    const user = await opened();
    expect(screen.getByRole('radio', { name: 'Portfolio' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'Position' })).not.toBeChecked();
    await user.click(screen.getByRole('radio', { name: 'Position' }));
    expect(await screen.findByText('No families for this profile yet.')).toBeInTheDocument();
    expect(useProfileStore.getState().portfolio).toBe(false);
  });

  it('shows the rows, and the open one against holding, 60/40 and its newest shares', async () => {
    const user = await opened();
    const rows = within(screen.getByRole('table', { name: 'Portfolio rows' }));
    expect(rows.getByRole('row', { name: /^1 Fixed.* 0\.99 Yes 6\.00% —/ })).toBeInTheDocument();
    expect(rows.getByRole('row', { name: /^2 Search.* No 6\.00% 4 of 5/ })).toBeInTheDocument();
    const fixed = screen.getByLabelText('Details of Fixed');
    expect(fixed).toHaveTextContent('Its choice now: 1 month, 3 months; every month.');
    expect(fixed).toHaveTextContent('60% SPY and 40% IEF over the same days: 7.00% a year');
    const account = within(within(fixed).getByRole('table', { name: 'Account of Fixed' }));
    expect(account.getByRole('row', { name: 'Deepest fall −7.00% −42.00%' })).toBeInTheDocument();
    const shares = within(within(fixed).getByRole('table', { name: 'Shares of Fixed' }));
    expect(shares.getByRole('row', { name: 'Cash — 42.50%' })).toBeInTheDocument();
    await user.click(rows.getByRole('button', { name: 'Search: x' }));
    const choices = within(screen.getByRole('table', { name: 'Choices of Search' }));
    expect(choices.getByText('1 week, 12 months; every week')).toBeInTheDocument();
  });

  it('sends the choices with the settings of Calculations; wrong times hold the run', async () => {
    const user = await opened();
    const times = screen.getByLabelText('Trend times to choose from, trading days');
    await user.clear(times);
    await user.type(times, '1, 21');
    await user.tab();
    expect(screen.getByText('Whole trading days from 2 to 504')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(sent).toEqual([]);
    await user.clear(times);
    await user.type(times, '63 8 21');
    await user.click(screen.getByRole('checkbox', { name: 'Every day' }));
    await user.click(screen.getByRole('checkbox', { name: 'Every week' }));
    expect(screen.getByText('8 days, 1 month, 3 months')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await waitFor(() => {
      expect(sent).toEqual([
        {
          url: 'run',
          body: { ...DEFAULTS, times: [8, 21, 63], rhythms: ['day', 'month'] },
        },
      ]);
    });
  });

  it('holds the run on too few symbols, and Defaults clears what was refused (BT6)', async () => {
    const user = await opened();
    const symbols = () => screen.getByLabelText('Symbols');
    const times = () => screen.getByLabelText('Trend times to choose from, trading days');
    await user.clear(symbols());
    await user.type(symbols(), 'spy');
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(symbols()).toHaveAccessibleDescription('At least 2 symbols.');
    expect(symbols()).toHaveFocus();
    expect(sent).toEqual([]);
    await user.clear(times());
    await user.type(times(), '1');
    const slippage = () => screen.getByLabelText('Slippage, bps');
    await user.clear(slippage());
    await user.type(slippage(), '-5');
    await user.click(screen.getByRole('button', { name: 'Defaults' }));
    expect(slippage()).toBeValid();
    expect(symbols()).toHaveValue('SPY, IEF, GLD');
    expect(symbols()).toBeValid();
    expect(times()).toHaveValue('5, 21, 63, 252');
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await waitFor(() => {
      expect(sent).toEqual([{ url: 'run', body: DEFAULTS }]);
    });
  });

  it("runs a row's robustness check, with its progress and Stop", async () => {
    const user = await opened();
    answer = board({
      running: 'passport',
      passport: { board: 'portfolio', row: 'fixed', status: 'running', done: 7, total: 68 },
    });
    await user.click(screen.getByRole('button', { name: 'Check robustness' }));
    await waitFor(() => {
      expect(sent).toEqual([{ url: 'passport', body: { way: 'fixed', keep_pct: 50 } }]);
    });
    expect(await screen.findByText('7 of 68 runs')).toBeInTheDocument();
    expect(screen.getByText(/A robustness check is running: one runs/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Run' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Stop the check' }));
    expect(sent.at(-1)?.url).toBe('stop');
  });

  it('reads a check in words: what was left, what failed, what could not run', async () => {
    const user = await opened();
    await user.click(screen.getByRole('button', { name: 'Search: x' }));
    const table = within(screen.getByRole('table', { name: 'Robustness of Search' }));
    const read = (name: RegExp) => table.getByRole('row', { name });
    expect(read(/^Costs doubled 96\.00% of its Sharpe left Yes 1\/1$/)).toBeInTheDocument();
    expect(read(/^A bar late 40\.00% .* No 0\/1$/)).toBeInTheDocument();
    expect(
      read(/98\.00% .* in the middle one of 12 runs, −20\.00% in the worst Yes 11\/12$/),
    ).toBeInTheDocument();
    expect(read(/Not run: On daily bars only — —$/)).toBeInTheDocument();
    expect(screen.getByText('Robustness: passed 4 of 5 tests.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check robustness again' })).toBeEnabled();
  });

  it('opens a paper account on a row, what it lacks ticked first (BT4)', async () => {
    useUiStore.setState({ view: 'chart', rowGo: null });
    const user = await opened();
    await user.click(screen.getByRole('button', { name: 'Search: x' }));
    await user.click(screen.getByRole('button', { name: 'Open a paper account' }));
    const dialog = within(screen.getByRole('dialog', { name: 'Open a paper account: Search' }));
    const open = dialog.getByRole('button', { name: 'Open the account' });
    // It did not do its role, and failed a robustness test: told, and ticked together.
    const told = dialog.getByRole('note', { name: 'Robustness warning' });
    expect(told).toHaveTextContent('out of sample it does not cut risk against holding');
    expect(told).toHaveTextContent('Search: it passed 4 of 5 robustness tests.');
    expect(open).toBeDisabled();
    expect(open).toHaveAccessibleDescription('Tick the robustness warning first.');
    await user.click(dialog.getByLabelText('I have seen this'));
    await user.clear(dialog.getByLabelText('Name'));
    expect(open).toHaveAccessibleDescription('Name the account.');
    await user.type(dialog.getByLabelText('Name'), 'My trend');
    expect(dialog.getByLabelText(/^Pause it when its record falls below/)).toBeChecked();
    await user.click(open);
    await waitFor(() => {
      expect(sent).toEqual([
        {
          url: 'account',
          body: { name: 'My trend', way: 'search', capital: 100_000, stop_below_band: true },
        },
      ]);
    });
    // To the account, in Agents.
    await waitFor(() => {
      expect(useUiStore.getState().rowGo).toMatchObject({ place: 'account', id: 'a1', row: null });
    });
    expect(useUiStore.getState().view).toBe('agents');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('tells before an account that the row failed on the holdout (BT6)', async () => {
    const fixed = row('fixed', {
      holdout: { first: '2016-10-03', account: row('fixed').account, passes: false },
    });
    answer = board({ run: { ...RUN, rows: [fixed] } });
    const user = await opened();
    await user.click(screen.getByRole('button', { name: 'Open a paper account' }));
    const dialog = within(screen.getByRole('dialog', { name: 'Open a paper account: Fixed' }));
    expect(dialog.getByRole('note', { name: 'Robustness warning' })).toHaveTextContent(
      'Fixed: on the holdout it does not cut risk against holding them.',
    );
    expect(dialog.queryByText(/not expected to beat holding/)).not.toBeInTheDocument();
  });

  it('says on its row that a rule fell before (BT4)', async () => {
    answer = board({
      fallen: {
        fixed: {
          board: 'portfolio',
          name: 'Fixed',
          side: 'long',
          role: 'risk',
          stage: 'paper',
          why: 'It fell in March',
          at: '2026-11-02T10:00:00Z',
          tries: 1,
          passed: null,
        },
      },
    });
    await opened();
    expect(screen.getByText('Fell before: paper account, 02/11/2026')).toHaveAttribute(
      'title',
      'It fell in March',
    );
  });

  it('has nothing to check on a row whose Sharpe is not above zero', async () => {
    const poor = row('fixed');
    poor.account.strategy.sharpe = -0.1;
    answer = board({ run: { ...RUN, rows: [poor] } });
    await opened();
    expect(screen.getByText(/not above zero: nothing to check/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check robustness' })).toBeDisabled();
  });
});

describe('trendText', () => {
  it('says trading days as people do, and reads typed ones', () => {
    expect([5, 10, 21, 252, 8, 30].map(timeText)).toEqual([
      '1 week',
      '2 weeks',
      '1 month',
      '12 months',
      '8 days',
      '30 days',
    ]);
    expect(pointText({ times: [5, 63], rhythm: 'two_weeks' })).toBe(
      '1 week, 3 months; every two weeks',
    );
    expect(timesIn('63, 5 5')).toEqual([5, 63]);
    for (const bad of ['', '2.5', 'abc', '505', '2 3 4 5 6 7 8 9 10']) {
      expect(typeof timesIn(bad)).toBe('string');
    }
  });

  it('exports each way beside holding', () => {
    const csv = trendPortfolio(RUN.rows);
    expect(csv.headers).toContain('hold_sharpe');
    expect(csv.rows[1]).toEqual(expect.arrayContaining(['search', '4 of 5', -0.42]));
  });
});
