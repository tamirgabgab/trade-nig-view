import { ALERT_DEFAULTS, SCAN_DEFAULTS, sanitizeAlertKnobs, sanitizeScan } from './scanView.ts';

describe('the scan and alert settings', () => {
  it('fall back to the defaults field by field', () => {
    expect(sanitizeScan(undefined)).toEqual(SCAN_DEFAULTS);
    expect(sanitizeAlertKnobs('x')).toEqual(ALERT_DEFAULTS);
    expect(
      sanitizeScan({ minutes: 30, volume_x: 1.5, side: 'up', rank_days: 2.5, min_dollar_volume: null,
        universe: true, rank: 'dollar_volume' }), // prettier-ignore
    ).toEqual({ ...SCAN_DEFAULTS, minutes: 30, volume_x: 1.5, min_dollar_volume: null,
      universe: true, rank: 'dollar_volume' }); // prettier-ignore
    expect(sanitizeAlertKnobs({ rearm_pct: 21, move_pct: 2, flat_by_lead_min: 10 })).toEqual({
      ...ALERT_DEFAULTS,
      move_pct: 2,
      flat_by_lead_min: 10,
    });
  });
});
