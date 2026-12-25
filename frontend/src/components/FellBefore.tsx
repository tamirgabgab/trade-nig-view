import type { Fall } from '../api/accounts.ts';
import { fellBefore } from './fallText.ts';
import t from './Leaderboard.module.css';

/** Under a board's row (BT4): this rule fell before the last run; why, on hover. */
export function FellBefore({ fall }: { fall: Fall | undefined }) {
  return fall === undefined ? null : (
    <span className={t.why} title={fall.why}>
      {fellBefore(fall)}
    </span>
  );
}
