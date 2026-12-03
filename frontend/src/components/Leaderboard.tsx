import { useState } from 'react';

import type { ProfileId } from '../api/leaderboard.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import f from './ForecastPanel.module.css';
import { LeaderboardBoard } from './LeaderboardBoard.tsx';

const PROFILES: [ProfileId, string][] = [
  ['day', 'Day'],
  ['swing', 'Swing'],
  ['position', 'Position'],
  ['long_term', 'Long-term'],
];

/**
 * The leaderboard of a profile (P4 B7, ADR 0050): every family of the profile, long only and long
 * and short (and short only when asked, AG2), walked forward on its symbols together as a
 * background job, ranked by the median out-of-sample Deflated Sharpe; the top row is run once on
 * the holdout; Save stores a row as "<Profile> — vN · <side>".
 */
export function Leaderboard() {
  const tabProfile = useStrategyStore((s) => s.profile);
  const [profile, setProfile] = useState<ProfileId>(tabProfile);
  return (
    <section className={f.section} aria-label="Leaderboard">
      <h3 className={f.heading}>Leaderboard</h3>
      <label className={f.field}>
        Profile
        <select
          value={profile}
          onChange={(event) => {
            setProfile(event.target.value as ProfileId);
          }}
        >
          {PROFILES.map(([id, label]) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <LeaderboardBoard key={profile} profile={profile} />
    </section>
  );
}
