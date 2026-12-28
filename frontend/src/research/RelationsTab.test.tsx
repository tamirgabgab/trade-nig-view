import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
import { jobRoutes, jsonResponse, renderWithQuery as render, stubApi } from '../test/render.tsx';
import { ResearchPage } from './ResearchPage.tsx';

// The Relations tab (QB5, ADR 0149), on stubbed answers.

const row = (symbol: string, state: string, p: number, sector = 'Information Technology') => ({
  symbol,
  name: `${symbol} Inc.`,
  sector,
  etf: sector === 'Financials' ? 'XLF' : 'XLK',
  cluster: 0,
  rho: 0.123456,
  lower: 0.4,
  p,
  q: p * 2,
  state,
  calibration: 756,
  covered: 240,
  measured: 252,
});

const result = {
  computed_at: '2026-11-20T22:10:00Z',
  as_of: '2026-11-20',
  inputs: 'abc',
  settings: 'def',
  source: 'returns',
  window: 504,
  break_window: 63,
  coverage: 0.95,
  fdr_q: 0.1,
  fdr_method: 'bh',
  stocks: 3,
  members: 4,
  left_out: [{ reason: 'no daily bars yet', count: 1, symbols: ['GONE'] }],
  signals: 2,
  edge: 1.23456,
  sigma2: 0.7,
  eigenvalues: [2, 1],
  clusters: [
    {
      id: 0,
      size: 2,
      symbols: ['AAPL', 'MSFT'],
      sectors: [{ sector: 'Information Technology', count: 2 }],
      mean_rho: 0.456789,
    },
    {
      id: 1,
      size: 1,
      symbols: ['JPM'],
      sectors: [{ sector: 'Financials', count: 1 }],
      mean_rho: null,
    },
  ],
  breaks: [
    row('AAPL', 'inside', 0.5),
    row('MSFT', 'break', 0.001),
    row('JPM', 'outside', 0.02, 'Financials'),
  ],
  covered: 720,
  measured: 756,
};

const factors = {
  subject: 'MSFT',
  days: 503,
  start: '2024-11-20',
  end: '2026-11-20',
  lags: 6,
  r2: 0.61,
  mean: 0.15,
  per_year: 252,
  rows: [
    {
      factor: 'alpha',
      label: 'Alpha',
      series: '',
      coef: 0.0001,
      t: 0.5,
      contribution: 0.0252,
    },
    {
      factor: 'market',
      label: 'Market',
      series: 'SPY',
      coef: 1.123,
      t: 12.3,
      contribution: 0.1,
    },
  ],
  sentence: 'MSFT moves 1.12 times the market; no factor tilt is significant.',
  note: 'Long-only factor ETFs less SPY measure tilts, not the academic long-short factors.',
  missing: [],
  significant: 2,
};

function stub(computed: boolean, run: Partial<typeof result> = {}) {
  const asked: string[] = [];
  stubApi({
    '/api/relations': () =>
      jsonResponse({
        result: computed ? { ...result, ...run } : null,
        stale: computed,
        job: null,
        groups: computed
          ? [
              { id: 'trading', label: "The trading universe's stocks", size: 3 },
              { id: 'cluster:0', label: 'Cluster 1', size: 2 },
            ]
          : [],
      }),
    ...jobRoutes('/api/relations/run', '/api/relations/jobs', result),
    '/api/relations/map': (url) => {
      asked.push(url.searchParams.get('group') ?? '');
      return jsonResponse({
        group: 'trading',
        label: "The trading universe's stocks",
        size: 3,
        nodes: [
          { symbol: 'AAPL', sector: 'Information Technology', cluster: 0 },
          { symbol: 'MSFT', sector: 'Information Technology', cluster: 0 },
          { symbol: 'JPM', sector: 'Financials', cluster: 1 },
        ],
        edges: [
          { a: 0, b: 1, rho: 0.6 },
          { a: 1, b: 2, rho: 0.2 },
        ],
      });
    },
    '/api/relations/series': () =>
      jsonResponse({
        symbol: 'MSFT',
        etf: 'XLK',
        time: ['2026-11-19', '2026-11-20'],
        rho: [0.5, 0.1],
        lower: [0.4, 0.4],
      }),
    '/api/relations/factors': () => jsonResponse(factors),
  });
  return asked;
}

beforeEach(() => {
  useUiStore.setState({ view: 'research' });
});

describe('the Relations tab', () => {
  it('says when nothing was computed, and Recompute runs it', async () => {
    stub(false);
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    let answer = (): void => undefined;
    const read = new Promise<void>((resolve) => {
      answer = resolve;
    });
    const get = globalThis.fetch;
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
      if (url.endsWith('/relations')) await read;
      return get(url, init);
    });
    await user.click(await screen.findByRole('tab', { name: 'Relations' }));
    expect(screen.queryByText(/Not computed yet/)).toBeNull();
    expect(screen.getByText('Reading the stored run…')).toBeInTheDocument();
    answer();
    expect(await screen.findByText(/Not computed yet/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Recompute' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('shows the run, the map, the clusters, the breaks first and a stock', async () => {
    const asked = stub(true);
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Relations' }));
    expect(await screen.findByLabelText('The run')).toHaveTextContent(
      'Breaks1 of 3: below a one-sided 95.00% range over 63 days, BH q ≤ 0.100',
    );
    expect(screen.getByLabelText('The run')).toHaveTextContent('λ+ = 1.23');
    expect(screen.getByLabelText('The run')).toHaveTextContent('Left out1, no daily bars yet');
    expect(screen.getByText(/Settings › Quant changed since this run/)).toBeInTheDocument();
    expect(
      await screen.findByRole('img', { name: /minimum spanning tree of 3 stocks/ }),
    ).toBeInTheDocument();
    expect(asked).toEqual(['trading']);

    // The breaks, a break first, then below its range, then inside; every number at 2 decimals.
    const breaks = screen.getByRole('region', { name: 'Correlation breaks' });
    const rows = within(breaks).getAllByRole('row').slice(1);
    expect(rows.map((r) => within(r).getByRole('rowheader').textContent)).toEqual([
      'MSFT',
      'JPM',
      'AAPL',
    ]);
    expect(rows[0]).toHaveTextContent('0.120.40');
    expect(rows[0]).toHaveTextContent('Break');

    // The first row is the stock shown: its series and factor exposure.
    expect(await screen.findByRole('heading', { name: 'MSFT' })).toBeInTheDocument();
    const card = await screen.findByRole('region', { name: "MSFT's factor exposure" });
    expect(await within(card).findByText(/moves 1.12 times the market/)).toBeInTheDocument();
    expect(within(card).getByRole('row', { name: /Market/ })).toHaveTextContent('1.12+12.30');

    // A cluster's button maps that cluster.
    await user.click(screen.getByRole('button', { name: 'Cluster 1' }));
    expect(asked.at(-1)).toBe('cluster:0');
    await user.click(rows[1] as HTMLElement);
    expect(await screen.findByRole('heading', { name: 'JPM' })).toBeInTheDocument();
  });

  it('names the FDR method of the run and states the survivorship limit', async () => {
    stub(true, { fdr_method: 'by' });
    const user = userEvent.setup();
    render(<ResearchPage className={undefined} />);
    await user.click(await screen.findByRole('tab', { name: 'Relations' }));
    expect(await screen.findByLabelText('The run')).toHaveTextContent('BY q ≤ 0.100');
    expect(
      screen.getByText(/Survivorship: the matrix and the breaks hold the members/),
    ).toBeInTheDocument();
  });
});
