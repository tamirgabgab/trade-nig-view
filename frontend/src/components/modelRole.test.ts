import { expect, it } from 'vitest';

import { cutsRisk, noEdgeText } from './modelRole.ts';

it("reads a saved model's role from its name's end, as the backend writes it (BT1)", () => {
  expect(cutsRisk('Position — v2 · long only · cuts risk')).toBe(true);
  expect(cutsRisk('Position — v2 · long only (does not cut risk)')).toBe(false);
  expect(cutsRisk(null)).toBe(false);
  expect(noEdgeText('Position — v2 · long only (does not cut risk)')).toMatch(/^does not cut risk/);
  expect(noEdgeText('Position — v2 (does not beat buy-and-hold)')).toBe(
    'does not beat buy-and-hold',
  );
});
