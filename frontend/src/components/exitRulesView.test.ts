import {
  CLOCK_DEFAULTS,
  EXIT_KNOB_DEFAULTS,
  flatByOf,
  sanitizeClock,
  sanitizeExitDefaults,
  sanitizeExitKnobs,
} from './exitRulesView.ts';

describe('exit rules settings', () => {
  it('keeps well-formed knobs and defaults the rest', () => {
    expect(sanitizeClock(undefined)).toEqual(CLOCK_DEFAULTS);
    expect(sanitizeClock({ k: 4, flat_by: 'time', flat_by_time: '15:30' })).toEqual({
      k: 4,
      flat_by: 'time',
      flat_by_time: '15:30',
    });
    expect(sanitizeClock({ k: 2.5, flat_by: 'x', flat_by_time: '25:00' })).toEqual(CLOCK_DEFAULTS);
    expect(sanitizeExitKnobs({ target_r: 0, stop_mae_pct: 95, spread_multiple: 21 })).toEqual({
      ...EXIT_KNOB_DEFAULTS,
      stop_mae_pct: 95,
    });
  });

  it('reads flat-by as the close or my time', () => {
    expect(flatByOf(CLOCK_DEFAULTS)).toBeNull();
    expect(flatByOf({ ...CLOCK_DEFAULTS, flat_by: 'time' })).toBe('15:55');
  });

  it('drops a malformed my default of the exit form', () => {
    expect(sanitizeExitDefaults({ rule: 'atr', percent: 1, k: 2 })).toEqual({
      rule: 'atr',
      percent: 1,
      k: 2,
    });
    expect(sanitizeExitDefaults({ rule: 'price', percent: 1, k: 2 })).toBeNull();
    expect(sanitizeExitDefaults({ rule: 'atr', percent: 0, k: 2 })).toBeNull();
    expect(sanitizeExitDefaults(null)).toBeNull();
  });
});
