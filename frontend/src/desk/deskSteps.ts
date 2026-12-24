import type { Schemas } from '../api/client.ts';
import { format } from '../components/formatNumber.ts';
import { symbolName } from '../components/symbolName.ts';

/**
 * The day-trade desk's steps (DT14, ADR 0135): one trade walked in the pack's order, each step a
 * part that already exists. This module only names each step's state from facts the endpoints
 * and the stores already hold; it computes no number.
 */
export type StepId = NonNullable<Schemas['DeskSettings']['hidden']>[number];

/** The pack's order. */
export const STEP_ORDER = [
  'scan',
  'news',
  'trigger',
  'exits',
  'history',
  'odds',
  'size',
  'check',
  'why',
  'alerts',
  'journal',
] as const satisfies readonly StepId[];

export const STEP_TITLES: Record<StepId, string> = {
  scan: 'Scan',
  news: 'News and earnings date',
  trigger: 'Trigger',
  exits: 'Exits',
  history: 'Setup history and session clock',
  odds: 'Calibrated odds and range',
  size: 'Size and evidence',
  check: 'Pre-trade check',
  why: 'Why card',
  alerts: 'Alerts from the plan',
  journal: 'Record in the journal',
};

/**
 * Done: nothing left to do on it. Waiting: it needs an action or time. Missing: an input it
 * needs is not there. Plan: it waits for the plan, which an earlier step (Exits) asks for: nothing
 * to do on it now (QW2). Blocked: it says no. Stale: it ran on another drawing or an earlier bar,
 * and its result feeds nothing after it.
 */
export type StepState = 'done' | 'waiting' | 'missing' | 'plan' | 'blocked' | 'stale';

export const STATE_WORDS: Record<StepState, string> = {
  done: 'Done',
  waiting: 'Waiting',
  missing: 'Missing',
  plan: 'Waits for the plan',
  blocked: 'Blocked',
  stale: 'Stale',
};

/** A Run (History, Odds) against the drawing and the chart's last bar now. */
export type RunFact =
  | 'none'
  | 'running'
  | 'failed'
  | 'fresh'
  /** The symbol, the entry, the stop, the target or the horizon is not the one it ran on. */
  | 'moved'
  /** A bar closed since it ran (the Odds Run only: the History Run is kept by the drawing). */
  | 'new_bar';

/** The Odds Run's fact: also of a drawing whose entry is not the last closed bar (DT17). */
export type OddsFact = RunFact | 'not_last';

export interface DeskFacts {
  symbol: string;
  /** A Bar Replay of this symbol is on: nothing is recorded, and the scan is of today. */
  replay: boolean;
  /** A seconds chart: its decisions are not kept (DT13). */
  seconds: boolean;
  /** The scan's answer for this symbol: its row's state, or why there is none. */
  scan: 'loading' | 'failed' | 'empty' | 'absent' | Schemas['ScanRow']['state'];
  /** The row closed beyond the range with too little volume (DT6). */
  volumeLow: boolean;
  /** Headlines newer than the last look (DT8); null: still loading; 'none': no news source. */
  fresh: number | 'none' | 'failed' | null;
  /** The next report against the trade (DT8); null: still loading. */
  earnings: 'none' | 'outside' | 'inside' | 'unknown' | 'failed' | null;
  /** A Trade plan drawing is on the chart. */
  drawn: boolean;
  /** The exit rules' answer for the drawing as it stands (DT3). */
  exits: 'loading' | 'failed' | 'ok' | 'refused';
  /** Why the exits are refused, in the endpoint's words. */
  exitsWhy: string | null;
  history: RunFact;
  /** Bars closed since the History Run (0: it ran on this bar; null: not known). */
  historyBars: number | null;
  /** Why this drawing's History Run failed, in the endpoint's words (null: not known). */
  historyError: string | null;
  /** The kept History Run is of the drawing as it stands: what Check sizes on, whatever
   *  a later Run did. */
  historyKept: boolean;
  odds: OddsFact;
  /** The fresh Odds Run gave no probability, and why ("not enough yet"). */
  oddsWhy: string | null;
  /** Why this drawing's Odds Run failed, in the endpoint's words (null: not known). */
  oddsError: string | null;
  /** The newest Odds Run, whose "why" card the desk shows, is this drawing's. */
  oddsCard: boolean;
  /** The size's answer (DT4). */
  size: 'loading' | 'failed' | 'ready';
  /** Units above 0. */
  sized: boolean;
  /** The check passed (DT5); its blocking reasons otherwise. */
  passed: boolean;
  blocks: readonly string[];
  /** Alert my plan's alerts on the symbol (DT7): none; both active at this drawing's prices;
   *  one of them paused, fired or deleted; or all at other prices. */
  alerts: 'none' | 'set' | 'partial' | 'moved';
  /** A decision on this drawing is in the journal today (DT13). */
  recorded: boolean;
  settings: Required<Schemas['DeskSettings']>;
}

export interface Step {
  id: StepId;
  title: string;
  state: StepState;
  /** Why, in words. */
  reason: string;
  /** The user acted on a later step while this one is not done: the desk guides, it does not gate. */
  skipped: boolean;
}

type Verdict = readonly [StepState, string];

/** Every step after Exits, which is the one that asks for the drawing. */
const NO_DRAWING: Verdict = ['plan', 'It reads the Trade plan drawing'];

const SCAN_ROW: Record<Exclude<Schemas['ScanRow']['state'], 'no_data'>, string> = {
  not_open: 'the market is not open yet',
  forming: 'its opening range is forming',
  waiting: 'no close beyond its range yet',
  triggered: 'it matched the rule',
  expired: 'its entry window ended',
};

function scan(f: DeskFacts): Verdict {
  if (f.replay) return ['missing', 'The scan is of today, not of the replay'];
  switch (f.scan) {
    case 'loading':
      return ['waiting', 'Scanning'];
    case 'failed':
      return ['missing', 'The scan failed: open the step and Scan now'];
    case 'empty':
      return ['missing', 'The open watchlist is empty: add symbols, or scan the universe'];
    case 'absent':
      return [
        'missing',
        `${symbolName(f.symbol)} is not in the scan: not in its symbols, or left out`,
      ];
    case 'no_data':
      return ['missing', `${symbolName(f.symbol)} has no bars today in the scan`];
    default:
      return ['done', `${symbolName(f.symbol)} is in the scan: ${SCAN_ROW[f.scan]}`];
  }
}

function trigger(f: DeskFacts): Verdict {
  if (f.replay) return ['missing', 'The scan is of today, not of the replay'];
  switch (f.scan) {
    case 'loading':
      return ['waiting', 'Scanning'];
    case 'failed':
    case 'empty':
    case 'absent':
      return ['missing', `No scan row for ${symbolName(f.symbol)}`];
    case 'not_open':
      return ['waiting', 'The market is not open yet'];
    case 'forming':
      return ['waiting', 'The opening range is forming'];
    case 'waiting':
      return [
        'waiting',
        f.volumeLow
          ? 'A bar closed beyond the range, but its volume was too low'
          : 'No close beyond the range yet',
      ];
    case 'triggered':
      return ['done', 'Matched the rule: a bar closed beyond the opening range (not a buy)'];
    case 'expired':
      return ['blocked', 'The entry window ended with no trigger'];
    case 'no_data':
      return ['missing', 'No bars today'];
  }
}

function news(f: DeskFacts): Verdict {
  if (f.seconds) return ['missing', 'Headlines are counted on bars of 1m or longer'];
  if (f.fresh === 'failed') return ['missing', 'The headlines could not be read'];
  if (f.earnings === 'failed') return ['missing', 'The earnings date could not be read'];
  if (f.fresh === null || f.earnings === null) return ['waiting', 'Reading the headlines'];
  if (f.earnings === 'unknown')
    return ['missing', 'The next earnings date is unknown: enter it in this step'];
  if (f.fresh !== 'none' && f.fresh > 0) return ['waiting', 'Headlines are new since you looked'];
  const read = f.fresh === 'none' ? 'No headlines are collected for it' : 'No headline is new';
  return [
    'done',
    f.earnings === 'inside' ? `${read}; earnings fall inside the trade (a warning)` : read,
  ];
}

function exits(f: DeskFacts): Verdict {
  if (!f.drawn) return ['missing', 'Draw the plan first: no Trade plan drawing on the chart'];
  switch (f.exits) {
    case 'loading':
      return ['waiting', 'Checking the stop and the target'];
    case 'failed':
      return ['missing', 'The exits could not be checked'];
    case 'refused':
      return ['blocked', f.exitsWhy ?? 'The stop or the target is refused'];
    case 'ok':
      return ['done', 'The stop and the target stand (a plan, not a guarantee)'];
  }
}

const failed = (line: string, why: string | null) => (why === null ? line : `${line}: ${why}`);

function history(f: DeskFacts): Verdict {
  if (!f.drawn) return NO_DRAWING;
  switch (f.history) {
    case 'none':
      return ['waiting', 'No History Run on this drawing: Run it'];
    case 'running':
      return ['waiting', 'Playing every past firing'];
    case 'failed':
      return ['missing', failed('The History Run failed', f.historyError)];
    case 'moved':
      return ['stale', 'The drawing moved since the History Run: Run it again'];
    // The History Run is kept by the drawing alone (as Check reads it).
    case 'new_bar':
    case 'fresh':
      return [
        'done',
        f.historyBars === null || f.historyBars === 0
          ? 'The History Run is of this drawing'
          : `The History Run is of this drawing, ${format(f.historyBars, 'count')} bars ago`,
      ];
  }
}

function odds(f: DeskFacts): Verdict {
  if (!f.drawn) return NO_DRAWING;
  switch (f.odds) {
    case 'none':
      return ['waiting', 'No Odds Run on this drawing: Run it'];
    case 'running':
      return ['waiting', 'Walking the model forward'];
    case 'failed':
      return ['missing', failed('The Odds Run failed', f.oddsError)];
    case 'moved':
      return ['stale', 'The drawing changed since the Odds Run: Run it again'];
    case 'new_bar':
      return ['stale', 'A new bar since the Odds Run: Run it again'];
    case 'not_last':
      return [
        'missing',
        "The drawing's entry is not the last closed bar: its odds are of then, not now (draw it on the last closed bar, or run the odds again once a forming bar closes)",
      ];
    case 'fresh':
      return f.oddsWhy === null
        ? ['done', 'The Odds Run is of this drawing and this bar']
        : ['missing', `No probability: ${f.oddsWhy}`];
  }
}

function size(f: DeskFacts): Verdict {
  if (!f.drawn) return NO_DRAWING;
  if (f.size === 'loading') return ['waiting', 'Sizing against your limits'];
  if (f.size === 'failed') return ['missing', 'No size'];
  if (!f.sized) return ['blocked', 'The size is 0: see the limits'];
  return [
    'done',
    f.historyKept
      ? 'Sized under every limit, with the History Run'
      : 'Sized under every limit, without a History Run (thin evidence)',
  ];
}

function check(f: DeskFacts): Verdict {
  if (!f.drawn) return NO_DRAWING;
  if (f.size === 'loading') return ['waiting', 'Checking'];
  if (f.size === 'failed') return ['missing', 'No check'];
  if (!f.passed) return ['blocked', f.blocks.length > 0 ? f.blocks.join('; ') : 'BLOCK'];
  return ['done', 'PASS'];
}

function why(f: DeskFacts): Verdict {
  if (!f.drawn) return NO_DRAWING;
  const [oddsState, oddsReason] = odds(f);
  if (oddsState === 'stale') return ['stale', 'The odds’ card is of an earlier Odds Run'];
  if (f.size !== 'ready') return size(f); // waiting for it, or none
  // Another Run cannot help (an older entry, no probability): the Odds step's own reason.
  if (oddsState === 'missing') return ['missing', oddsReason];
  if (oddsState !== 'done')
    return ['waiting', 'The size’s card is ready; the odds’ card needs an Odds Run'];
  if (!f.oddsCard)
    return [
      'waiting',
      'The newest Odds Run is not of this drawing as it stands (another drawing’s, or it failed): Run the odds on this one',
    ];
  return ['done', 'The odds’ and the size’s cards are of this drawing'];
}

function alerts(f: DeskFacts): Verdict {
  if (!f.drawn) return NO_DRAWING;
  switch (f.alerts) {
    case 'none':
      return ['waiting', 'No alerts on this plan'];
    case 'partial':
      return ['waiting', 'Not every alert of the plan is armed (paused, fired or deleted)'];
    case 'moved':
      return ['stale', 'The plan’s alerts are at other prices: the drawing moved'];
    case 'set':
      return ['done', 'The stop and the target are armed'];
  }
}

/** Why the desk records nothing now; undefined: it may. The Check tab asks for less. */
export function recordBar(f: DeskFacts): string | undefined {
  if (f.replay) return 'A Bar Replay is in the past: a decision is recorded only live';
  if (f.seconds) return 'A seconds chart is not kept: record it on 1m or longer';
  if (f.settings.require_history && !f.historyKept)
    return 'The desk asks for a History Run on this drawing first (Settings, Day trading, Desk)';
  return undefined;
}

/** Why the desk does not record "entered" now; undefined: it may. */
export function enteredBar(f: DeskFacts): string | undefined {
  return (
    recordBar(f) ??
    (!f.settings.no_entered_on_block
      ? undefined
      : f.size !== 'ready'
        ? 'The check has no answer now: the desk records it only as skipped until it has'
        : !f.passed
          ? 'The check blocks: the desk records it only as skipped (Settings, Day trading, Desk)'
          : undefined)
  );
}

function journal(f: DeskFacts): Verdict {
  if (!f.drawn) return NO_DRAWING;
  if (f.recorded)
    return ['done', 'A decision on this drawing is in the journal, since its entry bar'];
  const bar = recordBar(f);
  if (bar !== undefined) return ['blocked', bar];
  return [
    'waiting',
    enteredBar(f) === undefined ? 'No decision recorded yet' : 'Only “skipped” can be recorded',
  ];
}

const RULES: Record<StepId, (f: DeskFacts) => Verdict> = {
  scan,
  news,
  trigger,
  exits,
  history,
  odds,
  size,
  check,
  why,
  alerts,
  journal,
};

/**
 * The steps the user's own act completes: a Run, the plan's alerts, a recorded decision, and the
 * drawing itself (what the exits read). The size, the check and the cards answer by themselves,
 * so they leave nothing behind.
 */
const ACTS: readonly StepId[] = ['history', 'odds', 'alerts', 'journal'];

/** The desk's shown steps in the pack's order, each with its state and why. */
export function deskSteps(f: DeskFacts): Step[] {
  const all = STEP_ORDER.map((id) => {
    const [state, reason] = RULES[id](f);
    return { id, title: STEP_TITLES[id], state, reason };
  });
  const acted = all.findLastIndex((s) =>
    s.id === 'exits' ? f.drawn : ACTS.includes(s.id) && s.state === 'done',
  );
  return all
    .map((s, i) => ({
      ...s,
      // Passed over by a later act. A step that says no is not skipped: it stops the trade; nor
      // is a stale one: it was done, and the drawing or the bar moved on since.
      skipped: i < acted && (s.state === 'waiting' || s.state === 'missing'),
    }))
    .filter((s) => !f.settings.hidden.includes(s.id));
}
