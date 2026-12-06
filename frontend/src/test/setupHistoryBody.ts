import type { SetupGroup, SetupHistory } from '../api/setupHistory.ts';

/** A setup group: 40 firings, 14 targets, 25 stops (1 both), 1 neither. */
export function group(change: Partial<SetupGroup> = {}): SetupGroup {
  return {
    n: 40,
    target: 14,
    stop: 25,
    both: 1,
    neither: 1,
    mean_gross: 0.12,
    mean_net: 0.05,
    win_net: 1.95,
    loss_net: -1.04,
    break_even: 0.3478,
    hit: 0.359,
    ci: [0.226, 0.518],
    verdict: 'unclear',
    points: 1.12,
    bridge_hit: 0.37,
    bridge_mean_net: 0.08,
    lift: 0.03,
    t: 0.4,
    ...change,
  };
}

/** A `/api/setup-history` response on daily bars. */
export function setupHistoryBody(change: Partial<SetupHistory> = {}): SetupHistory {
  const cell = (regime: -1 | 0 | 1, high: boolean, n: number) => ({
    regime,
    high_vol: high,
    n,
    summary: n >= 20 ? group({ n }) : null,
  });
  return {
    symbol: 'AAPL',
    interval: '1D',
    side: 'long',
    h: 20,
    origin_time: '2025-09-29',
    recent_from: '2024-09-30',
    sigma: 0.0177,
    target_sigmas: 2.75,
    stop_sigmas: 1.43,
    all: group(),
    recent: group({ n: 8, target: 3, stop: 5, both: 0, neither: 0 }),
    baseline: group({ n: 6176, mean_net: 0.02, lift: null, t: null }),
    baseline_recent: group({ n: 250, lift: null, t: null }),
    cells: [cell(1, false, 22), cell(1, true, 5), cell(0, false, 8), cell(0, true, 3),
      cell(-1, false, 1), cell(-1, true, 1)], // prettier-ignore
    quantiles: [0.25, 0.5, 0.75, 0.9],
    excursions: [
      { group: 'all', mae: [0.2, 0.5, 0.9, 1.0], mfe: [0.3, 0.8, 1.6, 2.7] },
      { group: 'winners', mae: [0.1, 0.3, 0.5, 0.7], mfe: [2.7, 2.7, 2.7, 2.7] },
      { group: 'losers', mae: [1.0, 1.0, 1.0, 1.1], mfe: [0.1, 0.4, 0.8, 1.2] },
    ],
    exit_levels: {
      stop_r: 0.7,
      target_r: 0.8,
      stop_quantile: 0.9,
      target_quantile: 0.5,
      winners: 14,
      firings: 40,
    },
    firings: [
      { time: '2025-06-02', outcome: 'target', r_gross: 1.93, r_net: 1.89 },
      { time: '2025-07-14', outcome: 'stop', r_gross: -1, r_net: -1.03 },
    ],
    skipped: 2,
    open: 0,
    trials: 3,
    confidence: 0.983,
    spread: 'not_charged',
    spread_note: 'daily bars pay no spread (their fills are the auctions)',
    ...change,
  };
}
