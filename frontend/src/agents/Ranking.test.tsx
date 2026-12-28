import { onlineManager } from '@tanstack/react-query';
import { fireEvent, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { BoardRow, RankingSummary } from '../api/ranking.ts';
import { captureDownloads } from '../test/downloads.ts';
import { jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { Ranking } from './Ranking.tsx';
import { spread } from './rankingSpread.ts';

const test = (feature: string, h: number, passed: boolean) => ({
  feature,
  h,
  ic: passed ? 0.031 : 0.004,
  t: passed ? 3.2 : 0.4,
  p: passed ? 0.001 : 0.7,
  q: passed ? 0.004 : 0.8,
  passed,
  days: 2300,
  lags: Math.max(h - 1, 5),
  stocks: 480,
  gross: [0.001, 0.002, 0.003, 0.004, 0.006],
  net: [-0.001, 0, 0.001, 0.002, 0.004],
  sharpe: passed ? 0.9 : 0.1,
});

const verdict = (passed: boolean): BoardRow['check'] => ({
  passed,
  exit: false,
  reasons: passed
    ? []
    : [{ code: 'day_risk', block: true, text: 'The day risk is past the limit', fix: 'Smaller' }],
  loss: 95,
  day_risk: 95,
  correlated: 95,
});

const row = (symbol: string, passed: boolean): BoardRow => ({
  symbol,
  name: `${symbol} Inc.`,
  rank: 1,
  score: 1.2,
  entry: 100,
  stop: 95.123,
  target: 107.5,
  p: 0.41,
  p_low: 0.37,
  p_high: 0.45,
  e_r: 0.123456,
  e_r_low: 0.05,
  e_r_high: 0.2,
  cost_r: 0.04,
  neither: 0.1,
  labelled: 2000,
  beats_constant: true,
  why: null,
  units: 19,
  binding: 'max_loss',
  check: verdict(passed),
  sources: [
    {
      id: 'forecast',
      name: 'Forecast',
      status: 'kept',
      why: null,
      regime: false,
      skill: 0.01,
      q: 0.02,
    },
    {
      id: 'curve',
      name: 'Curve: TLT/IEF trend',
      status: 'zero',
      why: 'does not beat the constant out of sample after the false discovery rate',
      regime: true,
      skill: -0.01,
      q: 0.6,
    },
  ],
});

const summary = (passing: boolean): RankingSummary => ({
  computed_at: new Date(Date.now() - 3 * 3600 * 1000).toISOString(),
  as_of: '2026-12-11',
  inputs: 'abc',
  settings: 'k',
  first_day: '2016-01-04',
  horizons: [1, 5, 10, 21],
  horizon: 10,
  fdr_q: 0.1,
  fdr_method: 'bh',
  cost_bps: 10,
  min_stocks: 30,
  stocks: 612,
  members: 500,
  past: 640,
  missing: 64,
  survivorship: 'Point in time: an S&P 500 member counts only on its days in the index',
  left_out: [],
  tests: [test('momentum', 10, passing), test('beta', 10, false)],
  composite: [test('composite', 5, false), test('composite', 10, passing)],
  gate: passing,
  features: [
    {
      id: 'momentum',
      name: '12-1 momentum (QB6)',
      used: passing,
      sign: 1,
      why: passing ? 'alone: passes at 10 days' : 'alone: q 0.80 at 10 days',
    },
    {
      id: 'beta',
      name: 'Beta vs SPY, 60 days',
      used: passing,
      sign: -1,
      why: 'alone: q 0.80 at 10 days',
    },
  ],
  candidates: passing ? 120 : 0,
  board: passing ? [row('MSFT', true), row('JPM', false)] : [],
  skipped: passing ? [{ symbol: 'NVDA', e_r: 0.1, why: 'correlated with MSFT (0.81)' }] : [],
  board_note: passing
    ? 'Recheck with a fresh price inside the entry window before taking it'
    : 'No candidate: the composite did not pass the test, or no trading stock has one',
  regime: [{ id: 'curve', name: 'Curve: TLT/IEF trend', kept: 0, scored: 2 }],
  forward: [{ as_of: '2026-11-20', h: 10, stocks: 9, board: 0.012, universe: 0.008 }],
});

function stub(result: RankingSummary | null, stale = false) {
  stubApi({
    '/api/ranking': () => jsonResponse({ result, stale, job: null }),
    '/api/symbols': { body: [...SYMBOLS, { ...SYMBOLS[1], symbol: 'MSFT', decimals: 3 }] },
  });
}

describe('Ranking (QB8)', () => {
  it('reads the stored run with no internet: the backend is on this computer', async () => {
    onlineManager.setOnline(false);
    try {
      stub(null);
      renderWithQuery(<Ranking />);
      expect(await screen.findByRole('button', { name: 'Recompute' })).toBeEnabled();
    } finally {
      onlineManager.setOnline(true);
    }
  });

  it('says shown only and that nothing is computed yet', async () => {
    stub(null);
    renderWithQuery(<Ranking />);
    expect(screen.queryByText(/Not computed yet/)).toBeNull();
    expect(screen.getByRole('status')).toHaveTextContent('Reading the stored run…');
    expect(await screen.findByText(/Not computed yet/)).toBeInTheDocument();
    expect(screen.getByText(/Shown only:/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Recompute' })).toBeEnabled();
  });

  it('shows the tests, the board with its limits and the forward record', async () => {
    stub(summary(true), true);
    renderWithQuery(<Ranking />);
    expect(await screen.findByText(/Computed 3 h ago/)).toBeInTheDocument();
    expect(screen.getByText(/changed since this run/)).toBeInTheDocument();
    expect(screen.getByText(/64 of 640 left out \(10\.00%\)/)).toBeInTheDocument();
    expect(
      screen.getByText(
        /odds enter at the as-of close; the IC tests and the forward record at the next close/,
      ),
    ).toBeInTheDocument();
    const tests = screen.getByRole('table', { name: 'Feature tests' });
    expect(within(tests).getByText('Passes')).toBeInTheDocument();
    expect(within(tests).getByText('Fails')).toBeInTheDocument();
    const gate = screen.getByRole('table', { name: 'Composite tests' });
    expect(within(gate).getAllByText('Composite')).toHaveLength(2);
    expect(within(gate).getByText('Passes')).toBeInTheDocument();
    const board = screen.getByRole('table', { name: 'Ranking board' });
    expect(within(board).getByText('PASS')).toBeInTheDocument();
    expect(within(board).getByText('BLOCK')).toBeInTheDocument();
    expect(await within(board).findByText('95.123')).toBeInTheDocument(); // MSFT's tick
    expect(within(board).getByText('95.12')).toBeInTheDocument(); // JPM: not listed, 2
    expect(within(board).getAllByText('+0.12 [+0.05, +0.20]')).toHaveLength(2);
    expect(screen.getByText(/NVDA \(correlated with MSFT \(0\.81\)\)/)).toBeInTheDocument();
    expect(screen.queryByText(/\bbuy\b/i)).toBeNull();
    fireEvent.click(within(board).getByRole('button', { name: 'Details of JPM' }));
    expect(screen.getByText(/The day risk is past the limit/)).toBeInTheDocument();
    expect(screen.getByText(/Curve: TLT\/IEF trend: Weight 0, does not beat/)).toBeInTheDocument();
    const record = screen.getByRole('region', { name: 'Forward record' });
    expect(within(record).getByText('1.20%')).toBeInTheDocument();
  });

  it('downloads the board and the forward record at full precision', async () => {
    stub(summary(true));
    const files = captureDownloads();
    renderWithQuery(<Ranking />);
    fireEvent.click(await screen.findByRole('button', { name: 'Download CSV: ranking board' }));
    fireEvent.click(screen.getByRole('button', { name: 'Download CSV: forward record' }));
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(/^ranking_board_2026-12-11_\d{4}-\d{2}-\d{2}\.csv$/),
      expect.stringMatching(/^ranking_forward-record_\d{4}-\d{2}-\d{2}\.csv$/),
    ]);
    const board = (await files.text(0)).split('\r\n');
    expect(board[0]?.split(',').at(-1)).toBe('check_passed');
    expect(board.slice(1, -1).map((line) => line.split(',')[0])).toEqual(['MSFT', 'JPM']);
    expect(await files.text(1)).toBe(
      'as_of,h,stocks,board,universe\r\n2026-11-20,10,9,0.012,0.008\r\n',
    );
  });

  it('says when the composite does not pass', async () => {
    stub(summary(false));
    renderWithQuery(<Ranking />);
    expect(await screen.findByText(/The composite did not pass the test/)).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Ranking board' })).toBeNull();
    expect(screen.queryByText(/odds enter at the as-of close/)).toBeNull();
    expect(
      screen.getByText(/12-1 momentum \(QB6\): higher ranks higher \(set in advance\); alone: q/),
    ).toBeInTheDocument();
    expect(screen.getByText(/BH over its own 2 horizons/)).toBeInTheDocument();
  });

  it('says in one line why tests did not run, in place of their rows (BT5)', async () => {
    const base = summary(false);
    const none = { p: null, q: null };
    const empty = { ...test('composite', 5, false), ...none, ic: null, days: 0 };
    const short = { ...test('beta', 5, false), ...none, days: 1 };
    stub({ ...base, stocks: 4, composite: [empty], tests: [test('momentum', 10, false), short] });
    renderWithQuery(<Ranking />);
    // Some of them: the rows that ran, and the line.
    const table = await screen.findByRole('table', { name: 'Feature tests' });
    expect(within(table).getAllByRole('row')).toHaveLength(2);
    expect(
      screen.getByText('1 of 2 not tested: too few days, or no spread between them.'),
    ).toBeInTheDocument();
    // None: no table.
    expect(screen.queryByRole('table', { name: 'Composite tests' })).toBeNull();
    expect(
      screen.getByText('Not tested: a day needs 30 stocks, and 4 have bars.'),
    ).toBeInTheDocument();
  });
});

describe('spread (QB-D1)', () => {
  const t = (gross: (number | null)[], net: (number | null)[]) => ({
    ...test('composite', 21, true),
    gross,
    net,
  });

  it('is gross and net of both legs in the direction set in advance', () => {
    // Top 0.006 (cost 0.002), bottom 0.001 (cost 0.003): gross 0.005, net 0.005 - 0.005 = 0.
    const [g, n] = spread(t([0.001, 0.003, 0.006], [-0.002, 0.001, 0.004]), 1);
    expect(g).toBeCloseTo(0.005, 12);
    expect(n).toBeCloseTo(0, 12);
    // A lower-ranks-higher feature: the bottom over the top, still less both legs.
    const [g2, n2] = spread(t([0.001, 0.003, 0.006], [-0.002, 0.001, 0.004]), -1);
    expect(g2).toBeCloseTo(-0.005, 12);
    expect(n2).toBeCloseTo(-0.01, 12);
  });

  it('is empty without both ends', () => {
    expect(spread(t([null, 0.002], [null, 0.001]), 1)).toEqual([null, null]);
  });
});
