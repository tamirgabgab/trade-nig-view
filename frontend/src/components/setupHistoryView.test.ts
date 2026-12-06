import { group, setupHistoryBody } from '../test/setupHistoryBody.ts';
import {
  KNOB_DEFAULTS,
  sanitizeKnobs,
  sanitizeSetupDefaults,
  SETUP_DEFAULTS,
  setupHistoryVerdict,
} from './setupHistoryView.ts';

describe('sanitizeKnobs', () => {
  it('keeps well-formed knobs and defaults the rest', () => {
    expect(sanitizeKnobs(null)).toEqual(KNOB_DEFAULTS);
    expect(sanitizeKnobs({ confidence: 0.999999, min_cell: 'many' })).toEqual({
      ...KNOB_DEFAULTS,
      confidence: 0.999999,
    });
    expect(sanitizeKnobs({ confidence: 0.79 })).toEqual(KNOB_DEFAULTS);
    expect(sanitizeKnobs({ min_cell: 2.5, recent_days_daily: 400.5 })).toEqual(KNOB_DEFAULTS);
  });

  it('refuses a near grade at or past the far one', () => {
    expect(sanitizeKnobs({ near_points: 20, far_points: 15 })).toEqual(KNOB_DEFAULTS);
  });
});

describe('sanitizeSetupDefaults', () => {
  it('keeps a well-formed entry, null otherwise', () => {
    expect(sanitizeSetupDefaults(SETUP_DEFAULTS)).toEqual(SETUP_DEFAULTS);
    expect(sanitizeSetupDefaults({ ...SETUP_DEFAULTS, setup: 'rsi' })).toBeNull();
    expect(sanitizeSetupDefaults({ ...SETUP_DEFAULTS, minutes: 0 })).toBeNull();
    expect(sanitizeSetupDefaults({ ...SETUP_DEFAULTS, cost_pct: -1 })).toBeNull();
    expect(sanitizeSetupDefaults('orb')).toBeNull();
  });
});

describe('setupHistoryVerdict', () => {
  it('reads the net hit rate against its break-even, graded by the knobs', () => {
    const v = setupHistoryVerdict(setupHistoryBody(), KNOB_DEFAULTS);
    expect(v.badge).toBe('Cannot tell yet');
    expect(v.alert).toBe(false);
    expect(v.key).toBe('35.90%');
    expect(v.caption).toContain('Break-even 34.78%');
    expect(v.caption).toContain('3 configurations tried');
    expect(v.caption).toContain('near the break-even');
    expect(v.facts.map(([label]) => label)).toEqual([
      'Mean R, net',
      'Mean R, gross',
      'Against a random bar',
    ]);
  });

  it('grades a large distance and flags a loss to costs', () => {
    const far = setupHistoryBody({ all: group({ verdict: 'above', points: 17 }) });
    expect(setupHistoryVerdict(far, KNOB_DEFAULTS).caption).toContain('well above');
    const costs = setupHistoryVerdict(
      setupHistoryBody({ all: group({ verdict: 'costs', break_even: null, points: null }) }),
      KNOB_DEFAULTS,
    );
    expect(costs.badge).toBe('Costs eat the target');
    expect(costs.alert).toBe(true);
  });
});
