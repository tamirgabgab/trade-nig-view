import type { JournalDiagram, OddsIn } from '../api/journal.ts';
import { isRecord, type Schemas } from '../api/client.ts';
import type { PlanCalibration } from '../api/tradePlan.ts';
import type { OddsRun } from '../store/setupRunStore.ts';

/** Settings › Day trading › Journal (DT13, ADR 0133), as the backend's `JournalSettings`. */
export type JournalKnobs = Schemas['JournalSettings'];

export const JOURNAL_DEFAULTS: JournalKnobs = { bins: 10, min_bin: 5, min_brier: 20, min_tag: 5 };

/** [field, least, most] (the backend's bounds; all whole). */
const BOUNDS = [
  ['bins', 2, 20],
  ['min_bin', 1, 1000],
  ['min_brier', 1, 10_000],
  ['min_tag', 1, 1000],
] as const;

/** Only well-formed knobs survive (storage, the server, a file); the rest are the defaults. */
export function sanitizeJournalKnobs(v: unknown): JournalKnobs {
  const r = isRecord(v) ? v : {};
  const out = { ...JOURNAL_DEFAULTS };
  for (const [key, lo, hi] of BOUNDS) {
    const x = r[key];
    if (typeof x === 'number' && Number.isInteger(x) && x >= lo && x <= hi) out[key] = x;
  }
  return out;
}

export const OUTCOMES: Record<Schemas['DecisionOutcome']['code'], string> = {
  target: 'Target',
  stop: 'Stop',
  neither: 'Neither',
  not_filled: 'Not filled',
};

export const BROKE: Record<Schemas['DecisionRecord']['broke'][number], string> = {
  block: 'Entered against a BLOCK',
  size: 'Larger than the size',
};

/** The drawing the Check tab records now, as the Odds tab's Run must match it. */
export interface Drawn {
  symbol: string;
  interval: string;
  entry: number;
  stop: number;
  target: number;
  h: number;
  /** The chart's last bar (its time as the chart has it). */
  bar: string | number | undefined;
}

export const NEW_BAR = 'a new bar since the Odds Run';
export const NOT_LAST = "the drawing's entry is not the last closed bar"; // the journal's own text

/**
 * DT11's numbers to freeze with a decision: the Odds tab's last Run, only on this very drawing
 * and this last bar; else none and why.
 */
export function oddsFor(
  run: OddsRun | undefined,
  now: Drawn,
  at = Date.now() / 1000,
): { odds: OddsIn | null; missing: string | null } {
  if (run === undefined) return { odds: null, missing: 'not run on this drawing' };
  const same =
    run.symbol === now.symbol &&
    run.interval === now.interval &&
    run.entry === now.entry &&
    run.stop === now.stop &&
    run.target === now.target &&
    run.h === now.h;
  if (!same) return { odds: null, missing: 'the drawing changed since the Odds Run' };
  // Only a Run whose origin is the last closed bar now is the model's p (DT-D4), by the journal's
  // own rule on the close times the server gave; said before a new bar, since running the same
  // drawing again cannot help then.
  const last = run.closesAt <= at && (run.nextClosesAt === null || at < run.nextClosesAt);
  if (!last) return { odds: null, missing: NOT_LAST };
  if (run.bar !== now.bar) return { odds: null, missing: NEW_BAR };
  return { odds: run.odds, missing: null };
}

/** A diagram as the reliability chart draws it (a bin under the minimum is not drawn). */
export function calibrationOf(d: JournalDiagram): PlanCalibration {
  return {
    n: d.n,
    forecast: d.bins.map((b) => b.forecast),
    observed: d.bins.map((b) => b.observed),
    count: d.bins.map((b) => b.count),
    brier: d.brier ?? Number.NaN,
    brierBase: d.brier_constant ?? Number.NaN,
  };
}
