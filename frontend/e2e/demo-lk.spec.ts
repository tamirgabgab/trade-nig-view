import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase LK's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos LK` records it.
 */

test.afterEach(saveDemo);

async function addIndicator(page: Page, query: string, name: string) {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type(query);
  await expect(dialog.getByRole('option').first()).toContainText(name);
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  await page.mouse.move(0, 0);
}

const pane = (page: Page, name: string) => page.getByRole('list', { name: `${name} pane` });

async function legendNumber(page: Page, name: string, output: string): Promise<number> {
  const value = pane(page, name).locator(`[data-output="${output}"]`);
  await expect(value).toHaveText(/\d/);
  return Number(((await value.textContent()) ?? '').replace('−', '-'));
}

test('money flow: A/D, CMF, Chaikin Oscillator, Force Index and Klinger (LK1)', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');

  await demoStep(
    page,
    '1704',
    'Chaikin Money Flow: a share of the volume, from −1 to +1',
    async () => {
      await addIndicator(page, 'chaikin money', 'Chaikin Money Flow');
      const value = await legendNumber(page, 'CMF 20', 'cmf');
      expect(value).toBeGreaterThanOrEqual(-1);
      expect(value).toBeLessThanOrEqual(1);
    },
  );

  await demoStep(
    page,
    '1705',
    'A/D, Chaikin Oscillator, Elder Force Index and Klinger, each in its pane in volume units',
    async () => {
      await addIndicator(page, 'accumulation', 'Accumulation/Distribution');
      await expect(pane(page, 'A/D').locator('[data-output="ad"]')).toHaveText(/\d[KMB]$/);
      await addIndicator(page, 'chaikin osc', 'Chaikin Oscillator');
      await expect(pane(page, 'Chaikin Osc 3 10')).toBeVisible();
      await addIndicator(page, 'force', 'Elder Force Index');
      await expect(pane(page, 'EFI 13')).toBeVisible();
      await addIndicator(page, 'klinger', 'Klinger Oscillator');
      const klinger = pane(page, 'KVO 34 55 13');
      await expect(klinger.locator('[data-output="kvo"]')).toHaveText(/\d/);
      await expect(klinger.locator('[data-output="signal"]')).toHaveText(/\d/);
    },
  );
});

test('squeeze and trend quality: Squeeze, Choppiness, Vortex and Efficiency Ratio (LK2)', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');

  await demoStep(
    page,
    '1708',
    'Squeeze Momentum: the momentum histogram and the state, 1 on, 0 mixed, −1 off',
    async () => {
      await addIndicator(page, 'squeeze', 'Squeeze Momentum');
      const squeeze = pane(page, 'SQZ 20 2 20 1.5');
      await expect(squeeze.locator('[data-output="momentum"]')).toHaveText(/\d/);
      expect([-1, 0, 1]).toContain(await legendNumber(page, 'SQZ 20 2 20 1.5', 'state'));
    },
  );

  await demoStep(
    page,
    '1709',
    'Choppiness Index, Vortex and Efficiency Ratio, each in its pane',
    async () => {
      await addIndicator(page, 'choppiness', 'Choppiness Index');
      expect(await legendNumber(page, 'CHOP 14', 'chop')).toBeGreaterThanOrEqual(0);
      await addIndicator(page, 'vortex', 'Vortex Indicator');
      expect(await legendNumber(page, 'VI 14', 'plus')).toBeGreaterThanOrEqual(0);
      expect(await legendNumber(page, 'VI 14', 'minus')).toBeGreaterThanOrEqual(0);
      await addIndicator(page, 'efficiency', 'Efficiency Ratio');
      const er = await legendNumber(page, 'ER 10', 'er');
      expect(er).toBeGreaterThanOrEqual(0);
      expect(er).toBeLessThanOrEqual(1);
    },
  );
});
