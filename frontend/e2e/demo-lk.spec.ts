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
