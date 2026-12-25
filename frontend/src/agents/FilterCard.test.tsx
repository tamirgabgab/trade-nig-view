import { screen, waitFor, within } from '@testing-library/react';

import type { Calibration } from '../api/evaluation.ts';
import type { FilterRefit, FilterState, MetaFilter } from '../api/metaFilter.ts';
import { renderWithQuery, stubFetchJson } from '../test/render.tsx';
import { FilterCard } from './FilterCard.tsx';

const SHORT = { have: 30, need: 60, ok: false };
const CALIBRATION: Calibration = {
  enough: { have: 12, need: 100, ok: false },
  n: 0,
  forecast: [],
  observed: [],
  count: [],
  brier: null,
  brier_base: null,
};

const NONE: FilterRefit = {
  first: '2004-01-02',
  trades: 40,
  wins: 12,
  losses: 28,
  choice: 'none',
  why: 'Not enough yet (12 of 50 events)',
  epv: null,
  edf: null,
  left_out: [],
  tested: 20,
  taken: 20,
};

const side = (sharpe: number | null, deflated: number | null) => ({
  sharpe: {
    enough: sharpe === null ? SHORT : { have: 500, need: 60, ok: true },
    annual: sharpe,
    psr: null,
  },
  deflated,
  trades: {
    enough: { have: 300, need: 20, ok: true },
    hit_rate: 0.5,
    average_win: 2,
    average_loss: -1.5,
  },
});

const TRADE: MetaFilter['trades'][number] = {
  symbol: 'AAA',
  day: '2004-02-03',
  side: 1,
  ret: 0.012,
  holdout: false,
  refit: 0,
  p: null,
  taken: true,
  weight: 1,
  features: [null, null, null, null, null, null],
};

/** Too few trades: no filter, and every statistic says what it still needs. */
const YOUNG: MetaFilter = {
  rule: 'abcdef012345',
  exact: true,
  holdout_from: '2005-01-03',
  days: [12_000, 12_001, 12_002],
  without: [0.01, -0.02, 0.005],
  filtered: [0.01, -0.02, 0.005],
  unfiltered_stats: side(null, null),
  filtered_stats: side(null, null),
  null: { enough: { have: 0, need: 20, ok: false }, mean: null, random: null, p: null, edge: null },
  refits: [NONE],
  current: { ...NONE, first: null, trades: 60, tested: 0, taken: 0 },
  curves: [],
  calibration: CALIBRATION,
  trades: [TRADE],
  total: 60,
  taken: 60,
  blocked: 0,
  trials: 14,
};

/** Enough trades: a GAM that found an edge, its curves drawn. */
const GROWN: MetaFilter = {
  ...YOUNG,
  unfiltered_stats: side(0.8, 0.41),
  filtered_stats: side(1.3, 0.93),
  null: {
    enough: { have: 300, need: 20, ok: true },
    mean: 0.42,
    random: 0.11,
    p: 0.004,
    edge: true,
  },
  refits: [{ ...NONE, choice: 'gam', why: null, epv: 14.2, edf: 9.1, left_out: ['news', 'flow'] }],
  current: { ...NONE, first: null, choice: 'linear', why: null, epv: 9.5, tested: 0, taken: 0 },
  curves: [
    {
      feature: 'regime',
      label: 'Regime (variance-ratio z)',
      x: [-2, 0, 2],
      effect: [-0.4, 0, 0.4],
      sd: [0.1, 0.05, 0.1],
      slope: 0.4,
      slope_sd: 0.1,
    },
  ],
  trades: [{ ...TRADE, p: 0.31, taken: false }],
  taken: 180,
  blocked: 120,
};

const ready = (filter: MetaFilter): FilterState => ({ status: 'ready', filter, note: null });

describe('FilterCard (AG6)', () => {
  it('says "Not enough yet" under every threshold, never a number', async () => {
    stubFetchJson(200, ready(YOUNG));
    renderWithQuery(<FilterCard profile="position" model="M" zone="UTC" waiting={false} />);
    expect(
      await screen.findByText(
        'Not enough yet (0 of 20 trades taken by a fitted filter): no verdict.',
      ),
    ).toBeInTheDocument();
    // The statistics with enough behind them, and one line on the others (BT5).
    const table = screen.getByRole('table', { name: 'With and without the filter' });
    expect(
      within(table)
        .getAllByRole('rowheader')
        .map((h) => h.textContent),
    ).toEqual(['Hit rate', 'Average win and loss', 'Trades']);
    expect(
      screen.getByText('Sharpe, a year, Deflated Sharpe: not enough yet (30 of 60 daily returns).'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Refits' })).toBeNull();
    expect(
      screen.getByText('No filter in 2 of its 2 fits; now: Not enough yet (12 of 50 events).'),
    ).toBeInTheDocument();
    expect(screen.getByText('Not enough yet (12 of 100 independent outcomes)')).toBeInTheDocument();
    expect(screen.getByText('No filter')).toBeInTheDocument(); // the trade's: no model then
  });

  it('has no table when no statistic has enough behind it (BT5)', async () => {
    const few = side(null, null);
    few.trades.enough = { have: 4, need: 20, ok: false };
    const none = { ...YOUNG, unfiltered_stats: few, filtered_stats: few };
    stubFetchJson(200, ready({ ...none, total: 4, taken: 4 }));
    renderWithQuery(<FilterCard profile="position" model="M" zone="UTC" waiting={false} />);
    expect(await screen.findByText('4 trades: 4 taken, 0 passed on.')).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'With and without the filter' })).toBeNull();
    expect(
      screen.getByText('Hit rate, Average win and loss: not enough yet (4 of 20 trades).'),
    ).toBeInTheDocument();
  });

  it('shows its edge against the null, both sides, the refits and the curves', async () => {
    const fetch = vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify(ready(GROWN)), {
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );
    vi.stubGlobal('fetch', fetch);
    renderWithQuery(<FilterCard profile="swing" model="Swing — v2" zone="UTC" waiting={false} />);
    expect(
      await screen.findByText(/^An edge: \+0\.42% a trade against \+0\.11%/),
    ).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining('/recommendations/swing/filter?model=Swing%20%E2%80%94%20v2'),
      expect.anything(),
    );
    const table = screen.getByRole('table', { name: 'With and without the filter' });
    expect(
      within(table)
        .getAllByRole('link')
        .map((a) => a.textContent),
    ).toEqual(['Deflated Sharpe']);
    expect(within(table).getByText('0.41 over 14 trials')).toBeInTheDocument();
    expect(within(table).getByText('0.93 over 14 trials')).toBeInTheDocument();
    expect(within(table).getByText('180 taken, 120 passed on')).toBeInTheDocument();
    const refits = screen.getByRole('table', { name: 'Refits' });
    expect(
      within(refits).getByText('GAM (EPV 14.20, 9.10 effective parameters)'),
    ).toBeInTheDocument();
    expect(within(refits).getByText('news, flow')).toBeInTheDocument();
    expect(within(refits).getByText('Linear (EPV 9.50)')).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: /Regime \(variance-ratio z\): its term/ }),
    ).toBeInTheDocument();
    expect(screen.getByText(/slope 0.40 ± 0.10/)).toBeInTheDocument();
    expect(screen.getByText('Passed on')).toBeInTheDocument();
  });

  it('waits for its walk, says why there is none, and draws nothing without a model', async () => {
    stubFetchJson(200, { status: 'computing', filter: null, note: null });
    const { unmount } = renderWithQuery(
      <FilterCard profile="position" model="M" zone="UTC" waiting />,
    );
    expect(await screen.findByText(/walked once in the background/)).toBeInTheDocument();
    unmount();
    stubFetchJson(200, { status: 'failed', filter: null, note: 'It has no record' });
    renderWithQuery(<FilterCard profile="position" model="M" zone="UTC" waiting={false} />);
    expect(await screen.findByText('No filter: It has no record.')).toBeInTheDocument();
  });

  it('asks nothing for a board with no model', async () => {
    const fetch = vi.fn();
    vi.stubGlobal('fetch', fetch);
    const { container } = renderWithQuery(
      <FilterCard profile="position" model={null} zone="UTC" waiting={false} />,
    );
    await waitFor(() => {
      expect(container).toBeEmptyDOMElement();
    });
    expect(fetch).not.toHaveBeenCalled();
  });
});
