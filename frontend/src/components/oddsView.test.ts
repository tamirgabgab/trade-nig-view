import { oddsBody } from '../test/oddsBody.ts';
import { ODDS_DEFAULTS, oddsVerdict, sanitizeOddsKnobs } from './oddsView.ts';

it('keeps only well-formed knobs', () => {
  expect(sanitizeOddsKnobs(undefined)).toEqual(ODDS_DEFAULTS);
  expect(
    sanitizeOddsKnobs({
      coverage_low: 0.7,
      coverage_high: 0.95,
      calibration: 'platt',
      platt_below: 200,
      min_events: 30,
      min_residuals: 60,
      min_end_block: 30,
      beats_confidence: 0.99,
    }),
  ).toEqual({
    coverage_low: 0.7,
    coverage_high: 0.95,
    calibration: 'platt',
    platt_below: 200,
    min_events: 30,
    min_residuals: 60,
    min_end_block: 30,
    beats_confidence: 0.99,
  });
  const bad = sanitizeOddsKnobs({
    coverage_low: 0.95,
    coverage_high: 0.9,
    calibration: 'magic',
    platt_below: 2.5,
    min_events: 1,
  });
  expect(bad).toEqual(ODDS_DEFAULTS); // low above high falls back to both defaults
});

it('reads a model that beats the constant, and one that does not', () => {
  const beats = oddsVerdict(oddsBody({ beats_constant: true, brier: 0.2 }));
  expect(beats.badge).toBe('Beats the constant');
  expect(beats.alert).toBe(false);
  expect(beats.caption).toBe('A probability is information, not a recommendation.');
  const not = oddsVerdict(oddsBody());
  expect(not.badge).toBe('Does not beat the constant');
  expect(not.alert).toBe(true);
  expect(not.key).toBe('34.12%');
  expect(not.facts[0]).toEqual(['Brier, combined', '0.223', true]);
});

it('cannot tell when the model is better on the scored bars but not surely (DT17, D12)', () => {
  const unsure = oddsVerdict(oddsBody({ beats_constant: null, skill: 0.02, skill_low: -0.01 }));
  expect(unsure.badge).toBe('Cannot tell yet');
  expect(unsure.alert).toBe(false);
  expect(unsure.caption).toMatch(/not surely/);
  expect(unsure.facts).toContainEqual(['Skill, lower bound', '−0.010', true]);
  expect(oddsVerdict(oddsBody({ beats_constant: null, brier: null })).badge).toBe('Not enough yet');
});
