import { useProfileStore } from '../store/profileStore.ts';
import f from './ForecastPanel.module.css';
import t from './Leaderboard.module.css';
import { LeaderboardBoard } from './LeaderboardBoard.tsx';
import { PortfolioBoard } from './PortfolioBoard.tsx';
import { ProfilePicker } from './ProfilePicker.tsx';

/**
 * The leaderboard of a profile (P4 B7, ADR 0050): every family of the profile, long only and long
 * and short (and short only when asked, AG2), walked forward on its symbols together as a
 * background job, ranked by the median out-of-sample Deflated Sharpe; the top row is run once on
 * the holdout; Save stores a row as "<Profile> — vN · <side>". Its profile is the shared one (UX3);
 * a fifth choice, Portfolio, is one account of many assets by their trend (BT2).
 */
export function Leaderboard() {
  const { profile, setProfile, portfolio, showPortfolio } = useProfileStore();
  return (
    // A section: a board's Run waits on a refused value anywhere in it (`heldBy`).
    <section className={`${f.section} ${t.board}`} aria-label="Leaderboard">
      <ProfilePicker
        label="Profile"
        value={profile}
        onChange={setProfile}
        portfolio={portfolio}
        onPortfolio={showPortfolio}
      />
      {portfolio ? <PortfolioBoard /> : <LeaderboardBoard key={profile} profile={profile} />}
    </section>
  );
}
