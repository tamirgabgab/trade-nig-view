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
  closesAt: 1_300, // the origin bar (a 5m bar from 1,000) closes at 1,300
  nextClosesAt: null,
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
  expect(
    sanitizeJournalKnobs({ bins: 21, min_bin: 1000, min_brier: 10_000, min_tag: 1000 }),
  ).toEqual({ bins: 10, min_bin: 1000, min_brier: 10_000, min_tag: 1000 });
  // LP4's knob: an older saved document without it loads with its default
  expect(sanitizeJournalKnobs({ bins: 8, min_bin: 5, min_brier: 20, min_tag: 0 })).toEqual({
    ...JOURNAL_DEFAULTS,
    bins: 8,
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

it('freezes DT11 only while the origin is the last closed bar, on the clock as the journal', () => {
  // Forming until 1,300; the last closed bar from then until the bar after it closes (the server
  // gives both times): an older entry is said before a new bar, since running again cannot help.
  expect(oddsFor(RUN, NOW, 1_299)).toEqual({ odds: null, missing: NOT_LAST });
  expect(oddsFor(RUN, NOW, 1_300)).toEqual({ odds: RUN.odds, missing: null });
  const older = { ...RUN, nextClosesAt: 1_600 };
  expect(oddsFor(older, NOW, 1_599).odds).toBe(RUN.odds);
  expect(oddsFor(older, NOW, 1_600)).toEqual({ odds: null, missing: NOT_LAST });
  expect(oddsFor(older, { ...NOW, bar: 1_600 }, 1_600).missing).toBe(NOT_LAST);
  expect(oddsFor(RUN, { ...NOW, bar: 1_600 }, 1_700).missing).toBe('a new bar since the Odds Run');
});
