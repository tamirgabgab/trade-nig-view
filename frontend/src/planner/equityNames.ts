import type { WorldsMethod, WorldsMode } from '../store/equityStore.ts';
import {
  SALE_NAMES,
  type EquityLinkage,
  type EsppLeftover,
  type EsppPeriodStart,
  type EsppTrack,
  type RsuGrantIn,
} from '../store/equityStore.ts';

/** The Equity forms' choices and their names (the plan's forms and Settings › Equity, DEF9). */

export const LEFTOVER: readonly (readonly [EsppLeftover, string])[] = [
  ['carry', 'Carried to the next offering'],
  ['fraction', 'Bought as a fraction of a share'],
  ['refund', 'Refunded'],
];
export const TRACK: readonly (readonly [EsppTrack, string])[] = [
  ['102', 'Section 102, capital track'],
  ['3i', 'No trustee, section 102(c)'],
];
export const PERIOD: readonly (readonly [EsppPeriodStart, string])[] = [
  ['purchase', 'The purchase'],
  ['offering', 'The offering’s start'],
];
export const LINKAGE: readonly (readonly [EquityLinkage, string])[] = [
  ['currency', 'The share’s currency (the dollar)'],
  ['cpi', 'The CPI'],
];

/** Notes under a choice, in the form and in Settings › Equity (ES7, ADR 0275). */
export const PERIOD_NOTE =
  'The Tax Authority’s form 926 counts the 24 months from the purchase. From the offering’s start, a lot sold in between is taxed too little here.';
export const INSURANCE_NOTE =
  'Section 345A of the National Insurance Law charges it on the work income. Without it the tax here is too low.';
export const LINKAGE_NOTE =
  'What the price paid and the 102 value move by until the sale. The dollar is right when the company chose it in its plan; when it did not, the law links them to the CPI. The plan’s trustee or the payroll office can tell.';

export const GRANT_IN: readonly (readonly [RsuGrantIn, string])[] = [
  ['value', 'A value in the stock’s currency'],
  ['shares', 'Shares'],
];
export const EVERY = [
  ['1', 'Every month'],
  ['3', 'Every quarter'],
  ['12', 'Every year'],
] as const;
export const RSU_SALES = SALE_NAMES.map(
  ([sale, name]) => [sale, sale === 'quick' ? 'On the vest day' : name] as const,
);
export const MODE_NAMES: readonly (readonly [WorldsMode, string])[] = [
  ['simulate', 'Simulated worlds (history, then drawn)'],
  ['history', 'Every start of history'],
];
export const METHOD_NAMES: readonly (readonly [WorldsMethod, string])[] = [
  ['bootstrap', 'Block bootstrap (history in blocks)'],
  ['model', 'A model (correlated lognormals)'],
];
