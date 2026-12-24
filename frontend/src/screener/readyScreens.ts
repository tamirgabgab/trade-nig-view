import type { Ref } from '../components/ruleDraft.ts';
import type { Group } from './screenDraft.ts';

const field = (id: string): Ref => ({ kind: 'field', field: id });
const value = (n: number): Ref => ({ kind: 'value', value: n });
const indicator = (id: string, length: number, output: string): Ref => ({
  kind: 'indicator',
  id,
  params: { length },
  output,
  interval: null,
});

/** Screens to start from (UI2): each fills the form's rows, to change and run. Where to look, not
 *  a rule that was found to pay. */
export const READY_SCREENS: readonly { name: string; about: string; groups: Group[] }[] = [
  {
    name: 'Near the year’s high',
    about: 'The close less than 5% under the highest high of 252 bars',
    groups: [
      { op: 'and', rows: [{ left: field('from_high_52w_pct'), op: 'gt', right: value(-5) }] },
    ],
  },
  {
    name: 'Unusual volume',
    about: 'More than twice the mean volume of the 20 bars before',
    groups: [{ op: 'and', rows: [{ left: field('volume_ratio'), op: 'gt', right: value(2) }] }],
  },
  {
    name: 'A dip in an uptrend',
    about: 'RSI 14 under 30 with the close above its 200-bar average',
    groups: [
      {
        op: 'and',
        rows: [
          { left: indicator('rsi', 14, 'rsi'), op: 'lt', right: value(30) },
          { left: field('price'), op: 'gt', right: indicator('sma', 200, 'ma') },
        ],
      },
    ],
  },
  {
    name: 'Quiet before a move',
    about: 'Today’s volatility under 90% of the past year’s days',
    groups: [
      { op: 'and', rows: [{ left: field('volatility_percentile'), op: 'lt', right: value(10) }] },
    ],
  },
];
