import { useSettingsStore } from '../store/settingsStore.ts';
import { format } from './formatNumber.ts';
import { InfoPopover } from './InfoPopover.tsx';
import { LearnLink } from './LearnLink.tsx';

/** How the leaderboard ranks (UX8): behind the section's "?" rather than under its table. */
export function LeaderboardMethod() {
  // A new run's (Settings › Calculations, DEF6); a run records its own.
  const { holdout_pct, min_trades } = useSettingsStore((s) => s.calculations);
  return (
    <InfoPopover kind="help" label="How the leaderboard ranks">
      <p>
        Each family walks forward on the symbols together: each window&apos;s numbers with the best
        median in-sample Sharpe trade them all through the next.
      </p>
      <p>
        Ranked by median Deflated Sharpe, deflated by every configuration of every family tried on
        each symbol; {format(min_trades, 'count')} out-of-sample trades needed (a close at a
        window&apos;s end does not count). These and the holdout are a new run&apos;s (Settings ›
        Calculations): a run keeps its own, and a row&apos;s note says how many it needed.
      </p>
      <p>
        Holdout: the last {format(holdout_pct, 'count')}% of the span, run only for the top row and
        rows you save.{' '}
        <LearnLink target="backtesting-honestly#overfitting">Why so strict</LearnLink>
      </p>
    </InfoPopover>
  );
}
