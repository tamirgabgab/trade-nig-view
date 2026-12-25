import type { Fall } from '../api/accounts.ts';

/** Where a rule fell (BT4, ADR 0265). */
export const FALL_STAGES: Record<NonNullable<Fall['stage']>, string> = {
  out_of_sample: 'Out of sample',
  holdout: 'Holdout',
  robustness: 'Robustness check',
  paper: 'Paper account',
  dismissed: 'Dismissed by you',
};
