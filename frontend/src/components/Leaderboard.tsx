import { useProfileStore } from '../store/profileStore.ts';
import f from './ForecastPanel.module.css';
import { InfoPopover } from './InfoPopover.tsx';
import { LeaderboardBoard } from './LeaderboardBoard.tsx';
import { LearnLink } from './LearnLink.tsx';
import { ProfilePicker } from './ProfilePicker.tsx';

/**
 * The leaderboard of a profile (P4 B7, ADR 0050): every family of the profile, long only and long
 * and short (and short only when asked, AG2), walked forward on its symbols together as a
 * background job, ranked by the median out-of-sample Deflated Sharpe; the top row is run once on
 * the holdout; Save stores a row as "<Profile> — vN · <side>". Its profile is the shared one (UX3).
 */
export function Leaderboard() {
  const profile = useProfileStore((s) => s.profile);
  const setProfile = useProfileStore((s) => s.setProfile);
  return (
    <div className={f.section}>
      <ProfilePicker label="Profile" value={profile} onChange={setProfile} />
      <LeaderboardBoard key={profile} profile={profile} />
    </div>
  );
}

/** How the leaderboard ranks (UX8): behind the section's "?" rather than under its table. */
export function LeaderboardMethod() {
  return (
    <InfoPopover kind="help" label="How the leaderboard ranks">
      <p>
        Each family walks forward on the symbols together: each window&apos;s numbers with the best
        median in-sample Sharpe trade them all through the next.
      </p>
      <p>
        Ranked by median Deflated Sharpe, deflated by every configuration of every family tried on
        each symbol; 30 out-of-sample trades needed (a close at a window&apos;s end does not count).
      </p>
      <p>
        Holdout: the last 30% of the span, run only for the top row and rows you save.{' '}
        <LearnLink target="backtesting-honestly#overfitting">Why so strict</LearnLink>
      </p>
    </InfoPopover>
  );
}
