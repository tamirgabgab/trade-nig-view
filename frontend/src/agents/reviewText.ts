import type { Hypothesis } from '../api/claudeReviews.ts';
import { format } from '../components/formatNumber.ts';

const DAY_MS = 86_400_000;

/** A hypothesis's walk on the profile's leaderboard, in words. */
export function statusText(h: Hypothesis, label: string): string {
  switch (h.status) {
    case 'walked': {
      const dsr =
        h.median_dsr == null
          ? 'no Deflated Sharpe yet'
          : `median Deflated Sharpe ${format(h.median_dsr, 'ratio')}`;
      return `Walked forward: ${dsr}, beat buy-and-hold on ${String(h.beat ?? 0)} of ${String(h.scored ?? 0)} symbols (out of sample)`;
    }
    case 'walking':
      return `Walking forward on the ${label} leaderboard now`;
    case 'waiting':
      return 'Waiting: walks when the leaderboard running now ends';
    case 'stopped':
      return `Not walked yet: Run on the ${label} leaderboard walks it`;
    case 'needs_run':
      return `Not walked: the ${label} leaderboard has never run (run it in the Strategy tab)`;
  }
}

/** "today", "1 day ago", "N days ago". */
export function agoText(madeAt: string, now: number): string {
  const days = Math.floor((now - Date.parse(madeAt)) / DAY_MS);
  return days <= 0 ? 'today' : days === 1 ? '1 day ago' : `${String(days)} days ago`;
}
