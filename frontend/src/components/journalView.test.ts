import {
  JOURNAL_DEFAULTS,
  NOT_LAST,
  oddsFor,
  sanitizeJournalKnobs,
  type Drawn,
} from './journalView.ts';
import type { OddsRun } from '../store/setupRunStore.ts';

const NOW: Drawn = {
  symbol: 'AAPL',
  interval: '5m',
  entry: 100,
  stop: 99,
  target: 102,
  h: 12,
  bar: 1_000,
};
const RUN: OddsRun = {
  ...NOW,
  odds: {
    p: 0.41,
    why: null,
    origin_time: 1_000,
    beats_constant: true,
    brier: 0.2,
    brier_constant: 0.22,
  },
};

it('keeps only well-formed journal knobs', () => {
  expect(sanitizeJournalKnobs(undefined)).toEqual(JOURNAL_DEFAULTS);
  expect(sanitizeJournalKnobs({ bins: 5, min_bin: 0, min_brier: 2.5 })).toEqual({
    ...JOURNAL_DEFAULTS,
    bins: 5,
  });
  expect(sanitizeJournalKnobs({ bins: 21, min_bin: 1000, min_brier: 10_000 })).toEqual({
    bins: 10,
    min_bin: 1000,
    min_brier: 10_000,
  });
});

it('freezes DT11 only on the very drawing and bar it ran on', () => {
  expect(oddsFor(undefined, NOW)).toEqual({ odds: null, missing: 'not run on this drawing' });
  expect(oddsFor(RUN, NOW)).toEqual({ odds: RUN.odds, missing: null });
  expect(oddsFor(RUN, { ...NOW, target: 102.5 }).missing).toBe(
    'the drawing changed since the Odds Run',
  );
  expect(oddsFor(RUN, { ...NOW, h: 13 }).odds).toBeNull();
  expect(oddsFor(RUN, { ...NOW, interval: '1m' }).odds).toBeNull();
  expect(oddsFor(RUN, { ...NOW, bar: 1_300, before: 1_000 })).toEqual({
    odds: null,
    missing: 'a new bar since the Odds Run',
  });
});

it('freezes DT11 only from a Run of the last closed bar (DT17)', () => {
  const old = { ...RUN, odds: { ...RUN.odds, origin_time: 400 } };
  expect(oddsFor(old, NOW)).toEqual({ odds: null, missing: NOT_LAST });
  // A forming last bar: the bar before it is the last closed one.
  expect(
    oddsFor({ ...RUN, odds: { ...RUN.odds, origin_time: 700 } }, { ...NOW, before: 700 }).odds,
  ).not.toBeNull();
});

it('says not the last closed bar before a new bar when running again cannot help (code review)', () => {
  // Two bars on: the Run's origin is neither the last bar nor the one before it.
  expect(oddsFor(RUN, { ...NOW, bar: 1_600, before: 1_300 }).missing).toBe(NOT_LAST);
  // One bar on: running again gives an origin on the bar before the last, which counts.
  expect(oddsFor(RUN, { ...NOW, bar: 1_300, before: 1_000 }).missing).toBe(
    'a new bar since the Odds Run',
  );
});
