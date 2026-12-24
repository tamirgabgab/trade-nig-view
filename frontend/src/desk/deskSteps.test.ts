import { setSymbolNames } from '../components/symbolName.ts';
import {
  deskSteps,
  enteredBar,
  recordBar,
  STEP_ORDER,
  type DeskFacts,
  type RunFact,
  type StepId,
  type StepState,
} from './deskSteps.ts';

const SETTINGS = { require_history: true, no_entered_on_block: true, hidden: [] };

/** A trade with every step done. */
const DONE: DeskFacts = {
  symbol: 'AAPL',
  replay: false,
  seconds: false,
  scan: 'triggered',
  volumeLow: false,
  fresh: 0,
  earnings: 'outside',
  drawn: true,
  exits: 'ok',
  exitsWhy: null,
  history: 'fresh',
  historyBars: 0,
  historyError: null,
  historyKept: true,
  odds: 'fresh',
  oddsWhy: null,
  oddsError: null,
  oddsCard: true,
  size: 'ready',
  sized: true,
  passed: true,
  blocks: [],
  alerts: 'set',
  recorded: true,
  settings: SETTINGS,
};

/** The facts with `f` over DONE; a History Run that is not this drawing's leaves none kept,
 *  unless `f` says otherwise (a later Run that failed or runs keeps the earlier one). */
const facts = (f: Partial<DeskFacts>): DeskFacts => ({
  ...DONE,
  ...(f.history !== undefined && { historyKept: f.history === 'fresh' || f.history === 'new_bar' }),
  ...f,
});
const states = (f: Partial<DeskFacts>) =>
  Object.fromEntries(deskSteps(facts(f)).map((s) => [s.id, s.state])) as Record<StepId, StepState>;
const step = (f: Partial<DeskFacts>, id: StepId) => {
  const found = deskSteps(facts(f)).find((s) => s.id === id);
  if (found === undefined) throw new Error(`no step ${id}`);
  return found;
};

test('a trade walked to its end has every step done, in the pack’s order', () => {
  const steps = deskSteps(DONE);
  expect(steps.map((s) => s.id)).toEqual(STEP_ORDER);
  expect(steps.every((s) => s.state === 'done' && !s.skipped)).toBe(true);
});

test('before a drawing, Exits asks for it and the steps after it wait (QW2)', () => {
  const got = states({ drawn: false, recorded: false, alerts: 'none' });
  expect(got.exits).toBe('missing');
  for (const id of ['history', 'odds', 'size', 'check', 'why', 'alerts', 'journal'])
    expect(got[id as StepId]).toBe('plan');
  expect(got.scan).toBe('done');
  expect(states({ scan: 'no_data' }).scan).toBe('missing');
  expect(step({ drawn: false }, 'exits').reason).toMatch(/Draw the plan first/);
  expect(step({ drawn: false }, 'size').reason).toMatch(/reads the Trade plan drawing/);
});

test('the scan and its trigger: waiting, done, blocked, missing', () => {
  expect(states({ scan: 'loading' }).scan).toBe('waiting');
  expect(states({ scan: 'absent' }).scan).toBe('missing');
  setSymbolNames([{ symbol: 'BTC-USD', display: 'BTC' }]);
  expect(step({ symbol: 'BTC-USD', scan: 'absent' }, 'trigger').reason).toBe('No scan row for BTC');
  expect(states({ scan: 'empty' }).trigger).toBe('missing');
  expect(states({ scan: 'forming' })).toMatchObject({ scan: 'done', trigger: 'waiting' });
  expect(step({ scan: 'waiting', volumeLow: true }, 'trigger').reason).toMatch(/volume/);
  expect(states({ scan: 'expired' }).trigger).toBe('blocked');
  expect(step({}, 'trigger').reason).toMatch(/Matched the rule.*not a buy/);
  // A replay is of the past: today's scan says nothing about it.
  expect(states({ replay: true })).toMatchObject({ scan: 'missing', trigger: 'missing' });
});

test('news is done from facts only: nothing new and a known date', () => {
  expect(states({ fresh: null }).news).toBe('waiting');
  expect(states({ fresh: 2 }).news).toBe('waiting');
  expect(states({ earnings: 'unknown' }).news).toBe('missing');
  expect(states({ fresh: 'none', earnings: 'none' }).news).toBe('done');
  const inside = step({ earnings: 'inside' }, 'news');
  expect([inside.state, inside.reason]).toEqual([
    'done',
    'No headline is new; earnings fall inside the trade (a warning)',
  ]);
});

test('exits: refused blocks with the endpoint’s words', () => {
  expect(states({ exits: 'loading' }).exits).toBe('waiting');
  const refused = step({ exits: 'refused', exitsWhy: 'The stop is inside 3 spreads.' }, 'exits');
  expect([refused.state, refused.reason]).toEqual(['blocked', 'The stop is inside 3 spreads.']);
  expect(step({}, 'exits').reason).toMatch(/a plan, not a guarantee/);
});

test('a History Run is kept by the drawing: a new bar does not make it stale', () => {
  expect(states({ history: 'none' }).history).toBe('waiting');
  expect(states({ history: 'running' }).history).toBe('waiting');
  expect(states({ history: 'failed' }).history).toBe('missing');
  expect(states({ history: 'moved' }).history).toBe('stale');
  expect(states({ history: 'new_bar' }).history).toBe('done');
  expect(step({ history: 'new_bar', historyBars: 3 }, 'history').reason).toMatch(/3 bars ago/);
});

test('an Odds Run is stale on a moved drawing and on a new bar', () => {
  expect(states({ odds: 'none' }).odds).toBe('waiting');
  expect(states({ odds: 'moved' }).odds).toBe('stale');
  expect(states({ odds: 'new_bar' }).odds).toBe('stale');
  // The Why step says the same, not "needs an Odds Run" (the combined review).
  expect(step({ odds: 'not_last' }, 'why').reason).toMatch(/not the last closed bar/);
  const notLast = step({ odds: 'not_last' }, 'odds');
  expect(notLast.state).toBe('missing');
  expect(notLast.reason).toMatch(/not the last closed bar/);
  const none = step({ oddsWhy: 'not enough yet (12 of 50 events)' }, 'odds');
  expect([none.state, none.reason]).toEqual([
    'missing',
    'No probability: not enough yet (12 of 50 events)',
  ]);
});

test('the size, the check and the why card follow what feeds them', () => {
  expect(states({ size: 'loading' })).toMatchObject({
    size: 'waiting',
    check: 'waiting',
    why: 'waiting',
  });
  expect(states({ size: 'failed' })).toMatchObject({ size: 'missing', check: 'missing' });
  expect(states({ sized: false }).size).toBe('blocked');
  expect(step({ history: 'moved' }, 'size').reason).toMatch(/without a History Run/);
  const blocked = step({ passed: false, blocks: ['Past the entry window', 'Day risk'] }, 'check');
  expect([blocked.state, blocked.reason]).toEqual(['blocked', 'Past the entry window; Day risk']);
  expect(states({ odds: 'new_bar' }).why).toBe('stale');
  expect(states({ odds: 'none' }).why).toBe('waiting');
});

test('the plan’s alerts: none, armed, or at the prices of an earlier drawing', () => {
  expect(states({ alerts: 'none' }).alerts).toBe('waiting');
  expect(states({ alerts: 'moved' }).alerts).toBe('stale');
});

test('the desk’s two recording conditions, and the tab’s behaviour when they are off', () => {
  const open = { recorded: false };
  expect(recordBar({ ...DONE, ...open })).toBeUndefined();
  expect(states(open).journal).toBe('waiting');
  for (const history of ['none', 'moved', 'failed', 'running'] as const) {
    expect(recordBar(facts({ ...open, history }))).toMatch(/History Run/);
    expect(states({ ...open, history }).journal).toBe('blocked');
  }
  const off = { ...SETTINGS, require_history: false };
  expect(recordBar(facts({ ...open, history: 'none', settings: off }))).toBeUndefined();
  // A BLOCK refuses "entered" only: "skipped" stays, so the step still waits.
  const block = { ...DONE, ...open, passed: false, blocks: ['Day risk'] };
  expect(recordBar(block)).toBeUndefined();
  expect(enteredBar(block)).toMatch(/only as skipped/);
  expect(step({ ...open, passed: false }, 'journal').reason).toBe('Only “skipped” can be recorded');
  expect(
    enteredBar({ ...block, settings: { ...SETTINGS, no_entered_on_block: false } }),
  ).toBeUndefined();
  // Never in a replay or on a seconds chart, whatever the settings (DT13).
  expect(recordBar({ ...DONE, ...open, replay: true, settings: off })).toMatch(/Bar Replay/);
  expect(recordBar({ ...DONE, ...open, seconds: true, settings: off })).toMatch(/seconds chart/);
  expect(states({ ...open, replay: true }).journal).toBe('blocked');
});

test('a step the user acted past is marked skipped; one that says no is not', () => {
  const got = deskSteps(facts({ fresh: 3, scan: 'expired', history: 'none', recorded: false }));
  const skipped = got.filter((s) => s.skipped).map((s) => s.id);
  // news waits and the History was never run, while the alerts are armed; the trigger blocks
  expect(skipped).toEqual(['news', 'history']);
  expect(got.find((s) => s.id === 'trigger')?.state).toBe('blocked');
  // the size and the check answer by themselves: a drawing alone leaves no Run behind
  const drawn = deskSteps({
    ...DONE,
    fresh: 3,
    history: 'none',
    odds: 'none',
    alerts: 'none',
    recorded: false,
  });
  expect(drawn.filter((s) => s.skipped).map((s) => s.id)).toEqual(['news']);
  // nothing is skipped before an act
  const early = deskSteps({ ...DONE, fresh: 3, drawn: false, recorded: false, alerts: 'none' });
  expect(early.filter((s) => s.skipped)).toEqual([]);
  // a Run done then made stale by a new bar was not passed over
  const later = deskSteps({ ...DONE, odds: 'new_bar' });
  expect(later.find((s) => s.id === 'odds')).toMatchObject({ state: 'stale', skipped: false });
});

test('a query that is off or failed is said, not waited for', () => {
  expect(step({ ...DONE, seconds: true }, 'news').reason).toMatch(/1m or longer/);
  expect(step({ ...DONE, fresh: 'failed' }, 'news').state).toBe('missing');
  expect(step({ ...DONE, earnings: 'failed' }, 'news').reason).toMatch(/earnings date could not/);
  // a paused, fired or deleted alert of the plan is not armed, and the drawing did not move
  expect(step({ ...DONE, alerts: 'partial' }, 'alerts')).toMatchObject({ state: 'waiting' });
});

test('a hidden step is not shown and not counted as skipped', () => {
  const hidden: StepId[] = ['news', 'alerts'];
  const got = deskSteps({ ...DONE, fresh: 3, settings: { ...SETTINGS, hidden } });
  expect(got.map((s) => s.id)).toEqual(STEP_ORDER.filter((id) => !hidden.includes(id)));
  expect(got.some((s) => s.skipped)).toBe(false);
});

/** A seeded generator (mulberry32): the property runs the same draws every time. */
function draws(seed: number) {
  let a = seed;
  return <T>(of: readonly T[]): T => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return of[Math.floor((((t ^ (t >>> 14)) >>> 0) / 4294967296) * of.length)] as T;
  };
}

const RUNS: readonly RunFact[] = ['none', 'running', 'failed', 'fresh', 'moved', 'new_bar'];
const BOOL = [true, false] as const;

test('property: a stale Run is never shown as done, and feeds no step after it', () => {
  const pick = draws(14);
  for (let i = 0; i < 20_000; i += 1) {
    const history = pick(RUNS);
    // A kept Run of this drawing: always with fresh or new_bar, never with none or moved, and
    // either way while a later Run runs or failed.
    const kept =
      history === 'fresh' ||
      history === 'new_bar' ||
      (history !== 'none' && history !== 'moved' && pick(BOOL));
    const facts: DeskFacts = {
      symbol: 'AAPL',
      replay: pick(BOOL),
      seconds: pick(BOOL),
      scan: pick([
        'loading',
        'failed',
        'empty',
        'absent',
        'not_open',
        'forming',
        'waiting',
        'triggered',
        'expired',
        'no_data',
      ] as const),
      volumeLow: pick(BOOL),
      fresh: pick([null, 'none', 0, 4] as const),
      earnings: pick([null, 'none', 'outside', 'inside', 'unknown'] as const),
      drawn: pick(BOOL),
      exits: pick(['loading', 'failed', 'ok', 'refused'] as const),
      exitsWhy: pick([null, 'refused']),
      history,
      historyBars: pick([null, 0, 4]),
      historyError: null,
      historyKept: kept,
      odds: pick(RUNS),
      oddsWhy: pick([null, 'not enough yet']),
      oddsError: null,
      oddsCard: pick(BOOL),
      size: pick(['loading', 'failed', 'ready'] as const),
      sized: pick(BOOL),
      passed: pick(BOOL),
      blocks: pick([[], ['Day risk']]),
      alerts: pick(['none', 'set', 'moved'] as const),
      recorded: pick(BOOL),
      settings: {
        require_history: pick(BOOL),
        no_entered_on_block: pick(BOOL),
        hidden: pick([[], ['news'], ['history', 'odds']] as StepId[][]),
      },
    };
    const got = Object.fromEntries(deskSteps(facts).map((s) => [s.id, s])) as Partial<
      Record<StepId, ReturnType<typeof deskSteps>[number]>
    >;
    // The drawing moved: neither Run is done; a new bar: the Odds Run is not done.
    if (facts.history === 'moved') expect(got.history?.state ?? 'stale').not.toBe('done');
    if (facts.odds === 'moved' || facts.odds === 'new_bar') {
      expect(got.odds?.state ?? 'stale').not.toBe('done');
      // ...and the why card, which the Odds Run feeds, is not done on it either.
      expect(got.why?.state).not.toBe('done');
    }
    if (facts.alerts === 'moved') expect(got.alerts?.state).not.toBe('done');
    // A stale step is stale only with a drawing, and always says why.
    for (const s of Object.values(got)) {
      expect(s.reason.length).toBeGreaterThan(0);
      if (s.state === 'stale') expect(facts.drawn).toBe(true);
      if (s.state === 'done' || s.state === 'blocked') expect(s.skipped).toBe(false);
    }
    // With the condition on, the desk records nothing without a kept History Run of this drawing.
    if (facts.settings.require_history && !facts.historyKept)
      expect(recordBar(facts)).toBeDefined();
    // What bars every decision bars "entered" too.
    if (recordBar(facts) !== undefined) expect(enteredBar(facts)).toBe(recordBar(facts));
  }
});

test('a failed Run says the endpoint’s reason, not only that it failed (DT16)', () => {
  const why = 'AAPL: no volatility at the entry yet: about a month of bars before it (backfill)';
  expect(step({ history: 'failed', historyError: why }, 'history')).toMatchObject({
    state: 'missing',
    reason: `The History Run failed: ${why}`,
  });
  expect(step({ odds: 'failed', oddsError: 'the drawing is too short' }, 'odds').reason).toBe(
    'The Odds Run failed: the drawing is too short',
  );
  // No reason known (a network error): the plain line.
  expect(step({ history: 'failed', historyError: null }, 'history').reason).toBe(
    'The History Run failed',
  );
});

test('no “entered” while the check has no answer, as on a BLOCK (DT16)', () => {
  // A refetch that failed keeps the last BLOCK on screen: entered stays barred.
  expect(enteredBar({ ...DONE, size: 'failed', passed: false })).toMatch(/check/);
  expect(enteredBar({ ...DONE, size: 'loading', passed: true })).toMatch(/check/);
  expect(enteredBar(DONE)).toBeUndefined();
});

test('the why step waits when the newest Odds Run, whose card it shows, is another drawing’s', () => {
  expect(step({ oddsCard: false }, 'why')).toMatchObject({ state: 'waiting' });
  expect(step({ oddsCard: false }, 'why').reason).toMatch(/another drawing’s, or it failed/);
});

test('a blocked exit says its fix (DT16)', () => {
  expect(
    step({ exits: 'refused', exitsWhy: 'The stop is above. Fix: Put it below.' }, 'exits'),
  ).toMatchObject({ state: 'blocked', reason: 'The stop is above. Fix: Put it below.' });
});
