import { useProfileStore } from '../store/profileStore.ts';
import f from './ForecastPanel.module.css';
import { LeaderboardBoard } from './LeaderboardBoard.tsx';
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
    <section className={f.section} aria-label="Leaderboard">
      <h3 className={f.heading}>Leaderboard</h3>
      <ProfilePicker label="Profile" value={profile} onChange={setProfile} />
      <LeaderboardBoard key={profile} profile={profile} />
    </section>
  );
}
