import type { Fall } from '../api/accounts.ts';
import { formatDay } from './calendar.ts';
import { format, plural } from './formatNumber.ts';

/** Where a rule fell (BT4, ADR 0265). */
export const FALL_STAGES: Record<NonNullable<Fall['stage']>, string> = {
  out_of_sample: 'Out of sample',
  holdout: 'Holdout',
  robustness: 'Robustness check',
  paper: 'Paper account',
  dismissed: 'Dismissed by you',
};

/** "Fell before: robustness check, 2 Nov 2026, in 3 runs", for a rule's row on its board. */
export const fellBefore = (fall: Fall): string =>
  `Fell before: ${fall.stage === null ? '' : FALL_STAGES[fall.stage].toLowerCase()}, ${formatDay(fall.at.slice(0, 10))}${
    fall.tries > 1 ? `, in ${plural(fall.tries, 'run')}` : ''
  }`;

export const triesText = (fall: Fall): string =>
  fall.tries === 0 ? 'Never run' : format(fall.tries, 'count');
