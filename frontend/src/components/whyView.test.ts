import type { Schemas } from '../api/client.ts';
import { oddsBody } from '../test/oddsBody.ts';
import { format } from './formatNumber.ts';
import {
  inputText,
  mapText,
  sanitizeWhyKnobs,
  shownValue,
  starText,
  WHY_DEFAULTS,
} from './whyView.ts';

const explain = () => {
  const e = oddsBody().explain;
  if (e === null) throw new Error('the body has a card');
  return e;
};
const p = (x: number) => format(x, 'fraction');

it('keeps well-formed knobs and drops the rest', () => {
  expect(sanitizeWhyKnobs(undefined)).toEqual(WHY_DEFAULTS);
  expect(
    sanitizeWhyKnobs({ close_sigmas: 6, range_max: 1, steps: 8.5, range_tolerance: 0.1 }),
  ).toEqual({
    ...WHY_DEFAULTS,
    close_sigmas: 6,
    range_tolerance: 0.1,
  });
});

it('shows a flag as yes or no and a value by its kind', () => {
  expect(shownValue(1, 'flag')).toBe('Yes');
  expect(shownValue(0, 'flag')).toBe('No');
  expect(shownValue(null, 'ratio')).toBe('—');
  expect(shownValue(3, 'none')).toBe('—');
  expect(shownValue(0.4321, 'fraction')).toBe('43.21%');
  expect(shownValue(97.4321, 'price', 2)).toBe('97.43');
});

it('says where one input flips, a range on a flat step, a toggle or why none', () => {
  const [solved, none] = explain().inputs as [Schemas['InputOut'], Schemas['InputOut']];
  expect(inputText(solved, p)).toBe('at −0.88');
  expect(inputText({ ...solved, bands: [{ lo: 0.1, hi: 0.4 }] }, p)).toBe('from 0.10 to 0.40');
  expect(inputText(none, p)).toBe('no value in its range reaches the threshold');
  expect(inputText({ ...solved, bands: [{ lo: 0.5, hi: null }] }, p)).toBe('from 0.50 up');
  expect(inputText({ ...solved, bands: [{ lo: null, hi: -1 }] }, p)).toBe('up to −1.00');
  const toggle = { ...solved, shown: 'flag' as const, status: 'toggle' as const, toggled: 0.41 };
  expect(inputText(toggle, p)).toBe('toggled, p would be 41.00%');
});

it('states the log-odds that meets the break-even, and the map', () => {
  const e = explain();
  expect(starText(e)).toBe('at −0.71');
  expect(starText({ ...e, crossing: 'range', log_odds_star: { lo: -0.5, hi: null } })).toMatch(
    /^from −0.50 up \(a flat step/,
  );
  expect(starText({ ...e, crossing: 'never', log_odds_star: null })).toMatch(/^no log-odds/);
  expect(mapText(e.calibration)).toBe(
    'Isotonic: linear between (30.00%, 30.00%) and (40.00%, 37.00%)',
  );
  expect(mapText({ ...e.calibration, s1: 0.3, g1: 0.3 })).toBe(
    'Isotonic: flat at 30.00% beyond its knots',
  );
  expect(mapText({ ...e.calibration, s1: 0.30001, g1: 0.3 })).toBe(
    'Isotonic: flat at 30.00% on this step',
  );
  expect(mapText({ ...e.calibration, kind: 'platt', a: 1.2345, b: -0.5 })).toBe(
    'Platt: p = sigmoid(a · logit(s) + b), a = 1.23, b = −0.50',
  );
});
