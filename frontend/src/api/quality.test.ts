import { parseActions, parseQuality, parseScoreboard } from './quality.ts';

describe('data quality', () => {
  it('maps the cached series to camelCase', () => {
    const [series] = parseQuality({
      symbol: 'AAPL',
      series: [
        {
          series: '1m',
          source: 'alpaca',
          bars: 23_400,
          first: 1_764_000_000,
          last: 1_764_100_000,
          covered_from: '2026-09-29',
          covered_to: '2026-11-28',
          fetched_at: 1_764_200_000,
          stale: false,
          window_days: null,
          more_on_scroll: true,
          open_days: 1_795,
          unpriced_days: 1_158,
        },
      ],
    });
    expect(series).toEqual({
      series: '1m',
      source: 'alpaca',
      bars: 23_400,
      first: 1_764_000_000,
      last: 1_764_100_000,
      coveredFrom: '2026-09-29',
      coveredTo: '2026-11-28',
      fetchedAt: 1_764_200_000,
      stale: false,
      windowDays: null,
      moreOnScroll: true,
      openDays: 1_795,
      unpricedDays: 1_158,
    });
    expect(() => parseQuality({})).toThrow('data-quality');
  });

  it('keeps a missing statistic as null', () => {
    const score = parseScoreboard({
      symbol: 'AAPL',
      interval: '1m',
      common: 0,
      only_alpaca: 5,
      only_yahoo: 0,
      close_bp_median: null,
      close_bp_p99: null,
      close_bp_max: null,
      volume_ratio_median: null,
    });
    expect(score).toEqual({
      common: 0,
      onlyAlpaca: 5,
      onlyYahoo: 0,
      closeBpMedian: null,
      closeBpP99: null,
      closeBpMax: null,
      volumeRatioMedian: null,
    });
  });
});

describe('corporate actions', () => {
  const ROW = {
    kind: 'split',
    alpaca_date: '2024-06-10',
    alpaca: 10,
    yahoo_date: '2024-06-10',
    yahoo: 10,
    status: 'match',
  };

  it('maps the check to camelCase, and a 204 to null', () => {
    const check = parseActions({
      symbol: 'NVDA',
      start: '2016-01-01',
      end: '2026-11-27',
      rows: [ROW],
      other: [{ type: 'spin_offs', date: null, detail: 'new_symbol X' }],
      disagreements: 0,
    });
    expect(check).toEqual({
      start: '2016-01-01',
      end: '2026-11-27',
      rows: [
        {
          kind: 'split',
          alpacaDate: '2024-06-10',
          alpaca: 10,
          yahooDate: '2024-06-10',
          yahoo: 10,
          status: 'match',
        },
      ],
      other: [{ type: 'spin_offs', date: null, detail: 'new_symbol X' }],
      disagreements: 0,
    });
    expect(parseActions(null)).toBeNull();
  });

  it('rejects a malformed answer and an unknown status', () => {
    expect(() => parseActions({ rows: [] })).toThrow('data-quality/actions');
    expect(() => parseActions({ rows: [{ ...ROW, status: 'maybe' }], other: [] })).toThrow('maybe');
  });
});
