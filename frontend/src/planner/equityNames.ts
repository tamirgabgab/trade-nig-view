import type { WorldsMethod, WorldsMode } from '../store/equityStore.ts';
import {
  SALE_NAMES,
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
  ['3i', 'Section 3(i)'],
];
export const PERIOD: readonly (readonly [EsppPeriodStart, string])[] = [
  ['purchase', 'The purchase'],
  ['offering', 'The offering’s start'],
];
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
