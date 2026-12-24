import { screen, waitFor, within } from '@testing-library/react';
import { DEFAULT_CALC } from '../store/calcSettings.ts';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { beforeEach, describe, expect, it } from 'vitest';

import { DEFAULT_COSTS, type BacktestQuery } from '../api/backtest.ts';
import type { Luck, ResearchResult } from '../api/research.ts';
import type { Strategy } from '../api/strategies.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { LuckHistogram } from './LuckHistogram.tsx';
import { SavedResearch } from './SavedResearch.tsx';
import { StrategyResearch } from './StrategyResearch.tsx';

const STRATEGY: Strategy = { kind: 'python', profile: 'position', module: 'm', description: '' };
const QUERY: BacktestQuery = {
  symbol: 'AAPL',
  interval: '1D',
  strategy: STRATEGY,
  settings: { ...DEFAULT_COSTS, capital: 100000, cost_pct: 0.05 },
  start: null,
  until: null,
};

const metrics = (total: number) => ({
  net_profit: total * 1e5,
  total_return: total,
  cagr: total / 10,
  volatility: null,
  sharpe: null,
  sortino: null,
  max_drawdown: -0.2,
  max_drawdown_bars: 10,
  calmar: null,
  trades: 12,
  win_rate: null,
  profit_factor: null,
  expectancy: null,
  avg_r: null,
  exposure: 0.5,
});

const LUCK: Luck = {
  copies: 4,
  block_days: 21,
  total_return: 0.3,
  copy_returns: [-0.1, 0.0, 0.1, 0.5],
  better_than: 0.75,
};

const RESULT: ResearchResult = {
  symbol: 'AAPL',
  interval: '1D',
  first: '2015-01-02',
  last: '2024-12-31',
  history_limit: 250_000,
  calc: DEFAULT_CALC,
  bars: 2500,
  strategy: metrics(0.3),
  buy_and_hold: metrics(0.8),
  years: [
    { year: 2015, strategy: 0.1, buy_and_hold: 0.05, trades: 5 },
    { year: 2016, strategy: -0.05, buy_and_hold: 0.12, trades: 7 },
  ],
  costs: [0, 0.05, 0.1, 0.2].map((c) => ({
    cost_pct: c,
    total_return: 0.35 - c,
    cagr: null,
    trades: 12,
  })),
  break_even_cost_pct: null,
  variations: [
    {
      what: 'm length',
      base: 20,
      value: 22,
      change: 0.1,
      total_return: 0.4,
      cagr: null,
      trades: 9,
    },
    {
      what: 'm length',
      base: 20,
      value: 18,
      change: -0.1,
      total_return: 0.1,
      cagr: null,
      trades: 9,
    },
  ],
  watchlist: [
    { symbol: 'SPY', total_return: 0.2, cagr: 0.02, buy_and_hold_cagr: 0.07, trades: 8 },
    { symbol: 'NVDA', note: 'No cached 1D bars for NVDA' },
  ],
  regimes: [
    {
      regime: 'reversion',
      trades: 12,
      win_rate: 0.5,
      avg_return: 0.02,
      pnl: 3000,
      share_of_bars: 1,
    },
  ],
  volatility: [
    { tercile: 'low', trades: 4, win_rate: 1, avg_return: 0.05, pnl: 2000, share_of_bars: 0.34 },
    {
      tercile: 'high',
      trades: 8,
      win_rate: 0.25,
      avg_return: -0.01,
      pnl: 1000,
      share_of_bars: 0.33,
    },
  ],
  luck: LUCK,
  luck_note: null,
  summary: 'From 2015-01-02 to 2024-12-31: the template summary.',
};

const INFO = { enabled: true, models: [{ id: 'claude-haiku-5-5', label: 'Claude Haiku 5.5' }] };

describe('StrategyResearch', () => {
  beforeEach(() => {
    useWatchlistStore.setState({ active: 'Default' });
  });

  it('researches the backtest on the open watchlist, explains it and saves it', async () => {
    const posted: unknown[] = [];
    const saved: unknown[] = [];
    const explained: unknown[] = [];
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/research/run': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse(RESULT);
      },
      '/api/research/explain': (_url, init) => {
        explained.push(JSON.parse(init?.body as string));
        return jsonResponse({
          text: 'It did not hold across costs.',
          usage: {
            model: 'claude-haiku-5-5',
            calls: 1,
            input_tokens: 2000,
            output_tokens: 300,
            cache_read_tokens: 0,
            cache_write_tokens: 0,
            cost_usd: 0.0004,
          },
        });
      },
      '/api/research/AAPL%20research': (_url, init) => {
        saved.push(JSON.parse(init?.body as string));
        return jsonResponse({ name: 'AAPL research', revision: 1, updated_at: '' });
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<StrategyResearch query={QUERY} />);
    await screen.findByText(/Default \(\d+ symbols, cached bars\)/);
    await user.click(screen.getByRole('button', { name: 'Research' }));

    const view = await screen.findByRole('region', { name: 'Research results' });
    const [body] = posted as { symbols: string[] }[];
    expect(body).toMatchObject(QUERY);
    expect(body?.symbols.length).toBeGreaterThan(0); // the Default watchlist's symbols
    expect(view).toHaveTextContent('the template summary');
    expect(within(view).getByRole('table', { name: 'By year' })).toHaveTextContent('2016−5.00%');
    expect(view).toHaveTextContent('Still profitable at the highest cost tried.');
    expect(view).toHaveTextContent('2 variations tried');
    expect(view).toHaveTextContent('1 did better than this run');
    const watch = within(view).getByRole('table', { name: 'Watchlist' });
    expect(watch).toHaveTextContent('NVDANo cached 1D bars for NVDA');
    expect(within(view).getByRole('table', { name: 'Regimes' })).toHaveTextContent('reversion');
    const terciles = within(within(view).getByRole('table', { name: 'Volatility' })).getAllByRole(
      'row',
    );
    expect(terciles.map((r) => r.textContent)).toEqual([
      'TercileTradesAvg tradeOf the bars',
      'low45.00%34.00%',
      'high8−1.00%33.00%',
    ]);
    expect(within(view).getByRole('img')).toHaveAccessibleName(/beat 75.00% of them/);

    await user.selectOptions(within(view).getByLabelText('Effort'), 'low');
    await user.click(within(view).getByRole('button', { name: 'Explain in words' }));
    expect(await within(view).findByText('It did not hold across costs.')).toBeInTheDocument();
    expect(view).toHaveTextContent(
      '2,000 in · 300 out · 0 from cache · under $0.01 · Claude Haiku 5.5',
    );
    expect(explained[0]).toMatchObject({
      research: RESULT,
      strategy: STRATEGY,
      model: 'claude-opus-5-5',
      effort: 'low',
    });

    const name = screen.getByRole('textbox', { name: 'Research name' });
    await user.clear(name);
    await user.type(name, 'AAPL research');
    await user.click(screen.getByRole('button', { name: 'Save research' }));
    expect(await screen.findByText('Saved as “AAPL research”.')).toBeInTheDocument();
    expect(saved[0]).toMatchObject({
      revision: 0,
      research: { request: QUERY, result: RESULT, explanation: 'It did not hold across costs.' },
    });
    await user.click(screen.getByRole('button', { name: 'Save research' }));
    await waitFor(() => {
      expect(saved).toHaveLength(2);
    });
    expect(saved[1]).toMatchObject({ revision: 1 }); // saved again under its name: replaced
  });

  it('with interest on idle cash, says what the profit is above (BT1)', async () => {
    const calc = { ...DEFAULT_CALC, risk_free_pct: 2, cash_interest: true };
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/research/run': () => jsonResponse({ ...RESULT, calc, break_even_cost_pct: 0 }),
    });
    renderWithQuery(<StrategyResearch query={QUERY} />);
    await screen.findByText(/Default \(\d+ symbols, cached bars\)/);
    await userEvent.setup().click(screen.getByRole('button', { name: 'Research' }));
    // Its table shows a return above 0 at no commission: less than the cash alone earned.
    expect(await screen.findByRole('region', { name: 'Research results' })).toHaveTextContent(
      'Not profitable above what idle cash alone earned even without commission.',
    );
  });

  it('drops an explanation that lands after the research was run again (V5b-2)', async () => {
    let runs = 0;
    let explain: (() => void) | undefined;
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/research/run': () => {
        runs += 1;
        return jsonResponse(runs === 1 ? RESULT : { ...RESULT, summary: 'The second run.' });
      },
      '/api/research/explain': () =>
        new Promise<Response>((resolve) => {
          explain = () => {
            void jsonResponse({ text: 'About the first run.', usage: null }).then(resolve);
          };
        }),
    });
    const user = userEvent.setup();
    renderWithQuery(<StrategyResearch query={QUERY} />);
    await screen.findByText(/Default \(\d+ symbols, cached bars\)/);
    await user.click(screen.getByRole('button', { name: 'Research' }));
    const view = await screen.findByRole('region', { name: 'Research results' });
    await user.click(within(view).getByRole('button', { name: 'Explain in words' }));
    await user.click(screen.getByRole('button', { name: 'Research' }));
    expect(await screen.findByText('The second run.')).toBeInTheDocument();
    explain?.();
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Explain in words' })).toBeEnabled();
    });
    expect(screen.getByRole('region', { name: 'Research results' })).toHaveTextContent(
      'The second run.',
    );
    expect(screen.queryByText('About the first run.')).not.toBeInTheDocument();
  });

  it('saves a research with the request it was run with', async () => {
    const saved: unknown[] = [];
    stubApi({
      '/api/research/run': { body: RESULT },
      '/api/research/Mine': (_url, init) => {
        saved.push(JSON.parse(init?.body as string));
        return jsonResponse({ name: 'Mine', revision: 1, updated_at: '' });
      },
    });
    function Harness() {
      const [query, setQuery] = useState(QUERY);
      return (
        <>
          <button
            type="button"
            onClick={() => {
              setQuery({ ...QUERY, symbol: 'NVDA' });
            }}
          >
            Another backtest
          </button>
          <StrategyResearch query={query} />
        </>
      );
    }
    const user = userEvent.setup();
    renderWithQuery(<Harness />);
    await user.click(screen.getByRole('button', { name: 'Research' }));
    await screen.findByRole('region', { name: 'Research results' });
    await user.click(screen.getByRole('button', { name: 'Another backtest' }));
    await user.clear(screen.getByRole('textbox', { name: 'Research name' }));
    await user.type(screen.getByRole('textbox', { name: 'Research name' }), 'Mine');
    await user.click(screen.getByRole('button', { name: 'Save research' }));
    await waitFor(() => {
      expect(saved).toHaveLength(1);
    });
    expect(saved[0]).toMatchObject({ research: { request: { symbol: 'AAPL' } } });
  });

  it('says why there is no luck check', async () => {
    stubApi({
      '/api/research/run': {
        body: { ...RESULT, luck: null, luck_note: 'No luck check on minute bars yet.' },
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<StrategyResearch query={QUERY} />);
    await user.click(screen.getByRole('button', { name: 'Research' }));
    expect(await screen.findByText('No luck check on minute bars yet.')).toBeInTheDocument();
    expect(screen.getByText(/Claude is off/)).toBeInTheDocument();
  });
});

describe('SavedResearch', () => {
  /** Two saved researches, A and B; Claude's reading held until released. */
  function stubTwo() {
    const saved: string[] = [];
    let explain: (() => void) | undefined;
    const item = (name: string) => ({
      name,
      revision: 1,
      updated_at: '',
      symbol: 'AAPL',
      profile: 'position',
    });
    const route = (name: string) => (_url: URL, init?: RequestInit) => {
      if (init?.method === 'PUT') {
        saved.push(name);
        return jsonResponse({ name, revision: 2, updated_at: '' });
      }
      return jsonResponse({
        ...item(name),
        research: {
          request: { ...QUERY, symbols: [] },
          result: { ...RESULT, summary: `Research ${name}.` },
          explanation: null,
        },
      });
    };
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/research': { body: [item('A'), item('B')] },
      '/api/research/A': route('A'),
      '/api/research/B': route('B'),
      '/api/research/explain': () =>
        new Promise<Response>((resolve) => {
          explain = () => {
            void jsonResponse({ text: 'About A.', usage: null }).then(resolve);
          };
        }),
    });
    return { saved, explain: () => explain?.() };
  }

  it('drops a research that arrives after a later choice (V5b-3)', async () => {
    let release: (() => void) | undefined;
    const item = { revision: 1, updated_at: '', symbol: 'AAPL', profile: 'position' };
    const research = (name: string) =>
      jsonResponse({
        ...item,
        name,
        research: {
          request: { ...QUERY, symbols: [] },
          result: { ...RESULT, summary: `Research ${name}.` },
          explanation: null,
        },
      });
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/research': {
        body: [
          { ...item, name: 'A' },
          { ...item, name: 'B' },
        ],
      },
      '/api/research/A': () =>
        new Promise<Response>((resolve) => {
          release = () => {
            void research('A').then(resolve);
          };
        }),
      '/api/research/B': () => research('B'),
    });
    const user = userEvent.setup();
    renderWithQuery(<SavedResearch />);
    const select = await screen.findByRole('combobox', { name: 'Saved research' });
    await within(select).findByRole('option', { name: 'B (AAPL, position)' });
    await user.selectOptions(select, 'A');
    await user.selectOptions(select, 'B');
    expect(await screen.findByText('Research B.')).toBeInTheDocument();
    release?.();
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.getByRole('region', { name: 'Research results' })).toHaveTextContent(
      'Research B.',
    );
  });

  it('keeps the research opened since when an explanation is saved (V5b-2)', async () => {
    const api = stubTwo();
    const user = userEvent.setup();
    renderWithQuery(<SavedResearch />);
    const select = await screen.findByRole('combobox', { name: 'Saved research' });
    await within(select).findByRole('option', { name: 'B (AAPL, position)' });
    await user.selectOptions(select, 'A');
    expect(await screen.findByText('Research A.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Explain in words' }));
    await user.selectOptions(select, 'B');
    expect(await screen.findByText('Research B.')).toBeInTheDocument();
    api.explain();
    await waitFor(() => {
      expect(api.saved).toEqual(['A']); // kept with the research it explained
    });
    expect(screen.getByRole('region', { name: 'Research results' })).toHaveTextContent(
      'Research B.',
    );
    expect(select).toHaveValue('B');
  });

  it('reopens a research as it was saved and deletes it', async () => {
    const deleted: string[] = [];
    const mine = { name: 'Mine', revision: 2, updated_at: '', symbol: 'AAPL', profile: 'position' };
    stubApi({
      '/api/research': () => jsonResponse(deleted.length > 0 ? [] : [mine]),
      '/api/research/Mine': (url, init) => {
        if (init?.method === 'DELETE') {
          deleted.push(url.search);
          return Promise.resolve(new Response(null, { status: 204 }));
        }
        return jsonResponse({
          name: 'Mine',
          revision: 2,
          updated_at: '',
          research: {
            request: { ...QUERY, symbols: [] },
            result: RESULT,
            explanation: 'Read before.',
          },
        });
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<SavedResearch />);
    const select = await screen.findByRole('combobox', { name: 'Saved research' });
    await within(select).findByRole('option', { name: 'Mine (AAPL, position)' });
    await user.selectOptions(select, 'Mine');
    const view = await screen.findByRole('region', { name: 'Research results' });
    expect(view).toHaveTextContent('the template summary');
    expect(view).toHaveTextContent('Read before.');
    expect(screen.getByText('Python file m.py')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Delete research' }));
    expect(deleted).toEqual([]); // asked first
    await user.click(
      within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete research' }),
    );
    await waitFor(() => {
      expect(deleted).toEqual(['?revision=2']);
    });
    expect(await screen.findByText('Deleted “Mine”.')).toBeInTheDocument(); // the list is empty now
  });
});

describe('LuckHistogram', () => {
  it('bins the copies, marks this run and lists the bins', () => {
    renderWithQuery(<LuckHistogram luck={LUCK} />);
    const rows = within(screen.getByRole('table', { name: 'Shuffled copies by total return' }))
      .getAllByRole('row')
      .map((r) => Number(r.lastChild?.textContent));
    expect(rows).toHaveLength(10);
    expect(rows.reduce((a, b) => a + b, 0)).toBe(4);
    expect(screen.getByRole('img')).toHaveAccessibleName(
      'Total returns of 4 shuffled copies; this run, 30.00%, beat 75.00% of them',
    );
    expect(screen.getByText('this run')).toBeInTheDocument();
  });
});
