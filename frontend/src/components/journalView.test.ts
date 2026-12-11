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
  lastClosed: true,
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
  expect(oddsFor(RUN, { ...NOW, bar: 1_300 })).toEqual({
    odds: null,
    missing: 'a new bar since the Odds Run',
  });
});

it('freezes DT11 only from a Run whose origin was the last closed bar (the server says)', () => {
  // The server's origin_last_closed, the journal's own rule (a forming bar is not closed): an
  // older entry is said before a new bar, since running the same drawing again cannot help.
  expect(oddsFor({ ...RUN, lastClosed: false }, NOW)).toEqual({ odds: null, missing: NOT_LAST });
  expect(oddsFor({ ...RUN, lastClosed: false }, { ...NOW, bar: 1_600 }).missing).toBe(NOT_LAST);
  expect(oddsFor(RUN, { ...NOW, bar: 1_600 }).missing).toBe('a new bar since the Odds Run');
});
