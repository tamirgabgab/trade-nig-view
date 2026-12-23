import type { PlaneAxis } from '../api/plane.ts';
import { format } from './formatNumber.ts';

/** A value of an axis, as its kind is written. */
export const valueText = (axis: Pick<PlaneAxis, 'kind'>, value: number | null, decimals: number) =>
  format(value, axis.kind, axis.kind === 'price' ? { decimals } : {});

/** What a rule's state on a bar says. */
export const STATE_WORDS: Readonly<Record<string, string>> = {
  1: 'true',
  0: 'not true',
  '-': 'undecided',
};
