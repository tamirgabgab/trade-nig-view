import type { Fall } from '../api/accounts.ts';
import { formatDay } from './calendar.ts';
import { FALL_STAGES } from './fallText.ts';
import { plural } from './formatNumber.ts';
import t from './Leaderboard.module.css';

/** Under a board's row (BT4): this rule fell before the last run; why, on hover. */
export function FellBefore({ fall }: { fall: Fall | undefined }) {
  if (fall?.stage == null) return null;
  const runs = fall.tries > 1 ? `, tried in ${plural(fall.tries, 'run')}` : '';
  return (
    <span className={t.why} title={fall.why}>
      Fell before: {FALL_STAGES[fall.stage].toLowerCase()}, {formatDay(fall.at.slice(0, 10))}
      {runs}
    </span>
  );
}
