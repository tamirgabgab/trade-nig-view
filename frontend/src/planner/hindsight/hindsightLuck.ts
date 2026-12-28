import type { HindsightKnown, HindsightWay } from '../../api/hindsight.ts';
import { format } from '../../components/formatNumber.ts';
import { plainPercent } from '../plannerFormat.ts';

/** What the Hindsight tab says of ways that do not know the future (MX7): words and rows alone. */

const WAYS: Record<HindsightWay['key'], string> = {
  winner: 'The last winner',
  loser: 'The last loser',
  even: 'Equal split',
  index: 'S&P 500',
};

export interface WayRow {
  key: HindsightWay['key'] | 'ceiling';
  name: string;
  left: HindsightWay['left'];
  ofCeiling: number;
  /** Its final sum as the random routes' are: where it stands on their graph. */
  measured: number;
  /** The share of the random routes that left less; null: of the ceiling, which none passes. */
  beats: number | null;
}

/** The ceiling, and under it each way that knows nothing. */
export const wayRows = ({ ceiling, ceiling_measured, ways }: HindsightKnown): WayRow[] => [
  {
    key: 'ceiling',
    name: 'Knowing everything',
    left: ceiling,
    ofCeiling: 1,
    measured: ceiling_measured,
    beats: null,
  },
  ...ways.map((w) => ({
    key: w.key,
    name: WAYS[w.key],
    left: w.left,
    ofCeiling: w.of_ceiling,
    measured: w.measured,
    beats: w.beats,
  })),
];

export interface Luck {
  name: string;
  firsts: string;
  expected: string;
  chance: string;
  /** The share of the other stocks it did better than, in the mean. */
  better: string;
  betterChance: string;
}

/** Whether the first period's winner, and its loser, did better in the next than chance has it. */
export const luckRows = ({ pairs, winner, loser }: NonNullable<HindsightKnown['repeat']>): Luck[] =>
  (
    [
      ['The winner', winner],
      ['The loser', loser],
    ] as const
  ).map(([name, x]) => ({
    name,
    firsts: `${format(x.firsts, 'count')} of ${format(pairs.length, 'count')}`,
    expected: format(x.firsts_expected, 'number'),
    chance: plainPercent(x.firsts_chance),
    better: plainPercent(1 - x.place),
    betterChance: plainPercent(x.place_chance),
  }));

/** One in twenty: what is less likely than this by chance is worth a second look. */
const RARE = 0.05;

/** The answer to "does a winner go on winning", as far as so few periods can tell. */
export function luckText({ pairs, winner }: NonNullable<HindsightKnown['repeat']>): string {
  const those =
    pairs.length === 1 ? 'this one pair' : `these ${format(pairs.length, 'count')} pairs`;
  return winner.place_chance < RARE || winner.firsts_chance < RARE
    ? `In ${those} of periods winners did better afterwards than chance would often have it. The stocks were picked today, so it may be the picking.`
    : `In ${those} of periods there is no sign that a winner goes on winning: chance alone gives as much.`;
}

/** The pairs and the picks as their files have them. */
export const pairRow = (p: NonNullable<HindsightKnown['repeat']>['pairs'][number]) => ({
  first: p.first,
  middle: p.middle,
  last: p.last,
  stocks: p.stocks,
  winner: p.winner.symbol,
  winner_change: p.winner.before,
  winner_next_place: p.winner.place,
  winner_next_change: p.winner.after,
  loser: p.loser.symbol,
  loser_change: p.loser.before,
  loser_next_place: p.loser.place,
  loser_next_change: p.loser.after,
});
export const PAIR_FIELDS = [
  'first',
  'middle',
  'last',
  'stocks',
  'winner',
  'winner_change',
  'winner_next_place',
  'winner_next_change',
  'loser',
  'loser_change',
  'loser_next_place',
  'loser_next_change',
] as const;
export const PICK_FIELDS = ['date', 'winner', 'winner_change', 'loser', 'loser_change'] as const;
export const wayFile = ({ name, left, ofCeiling, measured, beats }: WayRow) => ({
  way: name,
  final: left.final,
  yearly: left.yearly,
  yearly_real: left.yearly_real,
  of_ceiling: ofCeiling,
  measured_as_the_routes: measured,
  left_more_than: beats,
});
export const WAY_FIELDS = [
  'way',
  'final',
  'yearly',
  'yearly_real',
  'of_ceiling',
  'measured_as_the_routes',
  'left_more_than',
] as const;
