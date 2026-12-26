import { readFileSync } from 'node:fs';

import { expect, test } from '@playwright/test';

import { walkApp } from './guideWalk.ts';

/**
 * Every control the app shows on the E2E data has a line in the user guide (Phase PU, ADR 0087).
 * `docs/guide/controls.json` maps each control (`Container › Name`, guideWalk.ts) to its section,
 * `<chapter slug>#<heading anchor>`:
 * - `controls`: exact keys; one the walk no longer finds is stale;
 * - `patterns`: regular expressions for names that carry data or state (a symbol, a price, a
 *   count, "Saving…"); one that matches nothing is stale;
 * - `manual`: controls seen only in some states (an error, a selected drawing) or months (December's
 *   bank checks, DC1): not walked, and fine when the walk meets one.
 * The backend's tests/unit/test_guide.py checks that every section named here is a heading (so no
 * entry is "todo" any more: Phase PU is closed).
 */
interface Controls {
  controls: Record<string, string>;
  patterns: Record<string, string>;
  manual: Record<string, string>;
}

// A missing control fails in 20 s rather than at the test's timeout. The ledger's day is Israel's:
// the form's is too, at every hour of the run.
test.use({ actionTimeout: 20_000, timezoneId: 'Asia/Jerusalem' });

const CONTROLS = new URL('../../docs/guide/controls.json', import.meta.url);

test('every control is in the user guide, and every guide entry is a control', async ({ page }) => {
  test.setTimeout(900_000);
  const { controls, patterns, manual } = JSON.parse(readFileSync(CONTROLS, 'utf8')) as Controls;
  const regexes = Object.keys(patterns).map((p) => ({ p, re: new RegExp(p, 'u') }));
  const found = await walkApp(page);
  const matched = new Set<string>();
  const undocumented: string[] = [];
  for (const [key, surface] of found) {
    if (key in controls || key in manual) continue;
    const hit = regexes.find(({ re }) => re.test(key));
    if (hit) matched.add(hit.p);
    else undocumented.push(`${key}  (seen on: ${surface})`);
  }
  expect(undocumented, 'controls with no entry in docs/guide/controls.json').toEqual([]);
  const stale = Object.keys(controls).filter((key) => !found.has(key));
  expect(stale, 'entries of docs/guide/controls.json the app no longer shows').toEqual([]);
  const unused = Object.keys(patterns).filter((p) => !matched.has(p));
  expect(unused, 'patterns of docs/guide/controls.json that match no control').toEqual([]);
});
