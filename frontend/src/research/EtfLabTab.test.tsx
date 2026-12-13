import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useSettingsStore } from '../store/settingsStore.ts';
import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jobRoutes, jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The ETF lab (QB2b, ADR 0145), on a stubbed answer.

const row = (
  method: string,
  sharpe: number | null,
  beatsEqual: boolean | null,
  beatsEtf: boolean | null,
) => ({
  method,
  weights: [0.5, 0.5],
  walked: sharpe !== null,
  mean: sharpe === null ? null : 0.1,
  vol: sharpe === null ? null : 0.15,
  sharpe,
  turnover: sharpe === null ? null : 0.9,
  cost: sharpe === null ? null : 0.00045,
  holdings: sharpe === null ? null : 1.9,
  tracking_error: sharpe === null ? null : 0.04,
  active_share: sharpe === null ? null : 0.12,
  beats_equal: beatsEqual,
  beats_etf: beatsEtf,
  deflated: sharpe === null ? null : 0.42,
  ruined: method === 'l1', // QB-D19: lost the whole stake
});

/** QB3: a family's tests, a row a setting (null: not tested). */
function family(benchmark: string, survives: (boolean | null)[]) {
  return {
    benchmark,
    params: { q: 0.1, method: 'bh', alpha: 0.05, block_days: 21, draws: 1000, seed: 0 },
    bars: 700,
    block_bars: 21,
    tested: 2,
    survivors: 1,
    discoveries: 1,
    spa_lower: 0.01,
    spa_consistent: 0.02,
    spa_upper: 0.03,
    rows: survives.map((s) =>
      s === null ? null : { t: 2, p: 0.004, q: 0.008, survives: s, fdr: s, hlz: false },
    ),
  };
}

const GRID = {
  computed_at: '2026-12-10T08:00:00Z',
  as_of: '2026-11-20',
  start: '2023-01-30',
  trials: 67,
  settings: 'abc123',
  etf: { mean: 0.12, vol: 0.17, sharpe: 0.7 },
  rows: [
    {
      method: 'equal',
      window: 126,
      risk_aversion: null,
      mean: 0.1,
      vol: 0.15,
      sharpe: 0.66,
      deflated: 0.3,
      beats_equal: null,
      beats_etf: false,
    },
    {
      method: 'optimum',
      window: 252,
      risk_aversion: 10,
      mean: 0.1,
      vol: 0.2,
      sharpe: 0.5,
      deflated: 0.1,
      beats_equal: false,
      beats_etf: false,
    },
    {
      method: 'capped',
      window: 504,
      risk_aversion: 3,
      mean: 0.12,
      vol: 0.15,
      sharpe: 0.8,
      deflated: 0.5,
      beats_equal: true,
      beats_etf: true,
    },
  ],
  vs_etf: family('etf', [null, false, true]),
  vs_equal: family('equal', [null, false, true]),
};

function stub(saved: unknown = null, matches = true) {
  const asked: URL[] = [];
  let started: RequestInit | undefined;
  stubApi({
    '/api/sectors/returns': { body: { groups: [], periods: [], basis: 'total', missing: [] } },
    '/api/sectors/etf-lab': (url: URL) => {
      asked.push(url);
      return jsonResponse({
        sets: [
          { id: 'sectors', label: 'SPY against the sector ETFs' },
          { id: 'Information Technology', label: 'XLK against Information Technology' },
        ],
        set: url.searchParams.get('set') ?? 'sectors', // none: the first
        etf: { symbol: 'SPY', display: 'SPY', name: 'S&P 500' },
        members: [
          { symbol: 'XLK', display: 'XLK', name: 'Technology' },
          { symbol: 'XLF', display: 'XLF', name: 'Financials' },
        ],
        grid: 'daily',
        periods: 252,
        as_of: '2026-11-20',
        start: '2022-02-10',
        cost: 0.0005,
        rows: [
          row('equal', 0.6, null, false),
          row('capped', 0.65, true, false),
          row('l1', 0.5, false, false),
          row('mad', null, null, null),
        ],
        etf_record: { mean: 0.12, vol: 0.17, sharpe: 0.7 },
        style: { weights: [0.42, 0.58], r2: 0.912, implied: [0.1, 0.12], mean: [0.11, 0.11] },
        trials: 0,
        saved,
        saved_matches: saved !== null && matches,
        survivorship: true,
        note: null,
        borrow: 0.01,
        deflated_note: saved === null ? 'Run Every setting for the deflated Sharpe' : null,
        missing: [],
        failed: [],
      });
    },
    ...jobRoutes(
      '/api/sectors/etf-lab/grid/job',
      '/api/sectors/etf-lab/grid/jobs',
      GRID,
      (init) => {
        started = init;
      },
    ),
  });
  return { last: () => asked.at(-1)?.searchParams, started: () => started };
}

beforeEach(() => {
  useUiStore.setState({ view: 'research' });
  useSettingsStore.setState({ quant: { ...QUANT_DEFAULTS, cap: 0.4 } });
});

describe('the ETF lab', () => {
  it('sends the set and the limits, and says in words who beats 1/N and the ETF', async () => {
    const api = stub();
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'ETF lab' }));
    const table = await screen.findByRole('table', {
      name: 'SPY against the portfolios of its members',
    });
    expect(api.last()?.get('set')).toBeNull(); // the backend's first set
    expect(screen.getByLabelText('Set')).toHaveValue('sectors');
    expect(api.last()?.get('cap')).toBe('0.4');
    expect(screen.getByText('Paper only:')).toBeInTheDocument();
    expect(screen.getByText('Survivorship:')).toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /Long-only, capped/ })).toHaveTextContent(
      'Beats 1/NDoes not beat SPY',
    );
    expect(within(table).getByRole('row', { name: /L1 limit/ })).toHaveTextContent(
      'Does not beat 1/NDoes not beat SPY',
    );
    expect(within(table).getByRole('row', { name: /L1 limit · Ruined/ })).toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /Long-only, capped/ })).not.toHaveTextContent(
      'Ruined',
    );
    expect(screen.getByText('Run Every setting for the deflated Sharpe.')).toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /Least MAD/ })).toHaveTextContent(
      'Walked forward only in Every setting',
    );
    expect(screen.getByRole('status')).toHaveTextContent(
      "Long-only, capped beat 1/N's Sharpe ratio net of costs; 1 of 2 do not. None beats SPY.",
    );
    const style = screen.getByRole('table', { name: /SPY's style weights/ });
    expect(within(style).getByRole('row', { name: /XLF/ })).toHaveTextContent(
      'XLF58.00%12.00%11.00%',
    );
    const r2 = screen.getByText('0.912'); // a statistic's 3 digits, marked for e2e/digits
    expect(r2).toHaveAttribute('data-digits');
    expect(r2.parentElement).toHaveTextContent(/explains 0\.912 of its variance/);
    expect(screen.getByText('Not run yet for this set.')).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Set'), 'Information Technology');
    expect(api.last()?.get('set')).toBe('Information Technology');
  });

  it('runs every setting in the background with the same request', async () => {
    const api = stub(GRID, false);
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'ETF lab' }));
    await user.click(await screen.findByRole('button', { name: 'Run every setting' }));
    const body = JSON.parse(api.started()?.body as string) as Record<string, unknown>;
    expect(body['set']).toBe('sectors');
    expect(body['cap']).toBe(0.4);
    expect(body).not.toHaveProperty('family'); // Settings' family fields are the defaults
    const grid = screen.getByRole('table', { name: "Every setting's walk" });
    expect(within(grid).getByRole('row', { name: /Mean-variance/ })).toHaveTextContent(
      'Mean-variance25210.00',
    );
    expect(within(grid).getByRole('row', { name: /Long-only, capped/ })).toHaveTextContent(
      'Long-only, capped5043.00',
    );
    // QB3: in words, against 1/N and against the ETF, never colour alone.
    expect(within(grid).getByRole('row', { name: /Long-only, capped/ })).toHaveTextContent(
      /Survives the family \(q 0\.008, p 0\.004\)Survives the family/,
    );
    expect(within(grid).getByRole('row', { name: /Mean-variance/ })).toHaveTextContent(
      /Does not survive the family/,
    );
    expect(within(grid).getAllByRole('row')[1]).toHaveTextContent(/The benchmarkNot tested$/);
    expect(screen.getByLabelText('Tests on the family against 1/N')).toHaveTextContent(
      '1 of 2 distinct candidates survive it',
    );
    expect(screen.getByText(/67 trials so far/)).toBeInTheDocument();
    expect(screen.getByText('Other settings:')).toBeInTheDocument(); // run with other settings
  });
});

describe('the ETF lab’s tests on the family (QB3)', () => {
  it('says a kept run used other family settings than Settings’ now', async () => {
    stub(GRID, true);
    useSettingsStore.setState({ quant: { ...QUANT_DEFAULTS, fdr_q: 0.05 } });
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'ETF lab' }));
    expect(await screen.findByText(/\(its tests on the family\)/)).toBeInTheDocument();
  });
});
