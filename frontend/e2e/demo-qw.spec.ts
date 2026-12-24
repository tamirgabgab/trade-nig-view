import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearDrawings, clearLedger, freshStart, openTab } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * Phase QW's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos QW` records it. QW1 (ADR 0248) and QW2 (ADR 0249): 1991 to 2001.
 */

test.afterEach(saveDemo);

test('gains and losses in two colours of your own', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  const settings = page.getByRole('dialog', { name: 'Settings' });
  const [blue, orange] = ['rgb(88, 166, 255)', 'rgb(255, 166, 87)'];

  await demoStep(
    page,
    '1991',
    'Settings › Appearance: My colors, a colour for gains and one for losses, with a preview',
    async () => {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      await settings.getByRole('tab', { name: 'Appearance' }).click();
      await settings.getByLabel('Gain and loss colors').selectOption('my_colors');
      await settings.getByLabel('Gains', { exact: true }).fill('#58a6ff');
      await settings.getByLabel('Losses', { exact: true }).fill('#ffa657');
      await expect(settings.getByText('+1.23%')).toHaveCSS('color', blue);
      await expect(settings.getByText('−1.23%')).toHaveCSS('color', orange);
    },
  );

  await demoStep(
    page,
    '1992',
    'A colour too dark for the theme is lightened until it reads: navy is shown as a light blue',
    async () => {
      await settings.getByLabel('Gains', { exact: true }).fill('#000080');
      const shown = settings.getByText('+1.23%');
      await expect(shown).not.toHaveCSS('color', blue);
      await expect(shown).not.toHaveCSS('color', 'rgb(0, 0, 128)');
      await settings.getByLabel('Gains', { exact: true }).fill('#58a6ff');
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '1993',
    'The watchlist and Markets take the pair; the candles stay green and red',
    async () => {
      await page.getByRole('button', { name: 'Markets', exact: true }).click();
      const movers = page.getByRole('region', { name: 'Movers' });
      await movers.getByRole('radio', { name: 'Down' }).check();
      await expect(movers.locator('td[class*="_down_"]').first()).toHaveCSS('color', orange);
      const candle = await page.evaluate(() =>
        getComputedStyle(document.documentElement).getPropertyValue('--color-up').trim(),
      );
      expect(candle).toBe('#089981');
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
    },
  );

  await demoStep(
    page,
    '1994',
    'Portfolio: gains in shekels are coloured, a value, a weight and a tax are not',
    async () => {
      await openTab(page, 'Portfolio');
      const holdings = page
        .getByRole('region', { name: 'Portfolio', exact: true })
        .getByRole('table', { name: 'Holdings' });
      const row = holdings.getByRole('row').filter({ hasText: 'AAPL' });
      await expect(row.locator('[data-dir]')).toHaveCount(1);
      await expect(row.locator('[data-dir="down"]')).toHaveCSS('color', orange);
    },
  );
  await clearLedger(page);
});

test('the frame holds: a silent server, the bar, the alert and the Desk', async ({ page }) => {
  await clearDrawings(page); // no plan yet
  await freshStart(page);
  await seedLedger(page);
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  const note = page.getByRole('alert').filter({ hasText: "ChartLab's server does not answer." });

  await demoStep(
    page,
    '1995',
    'The server stops: a note says so and from when the screen is; the holdings stay in place',
    async () => {
      await openTab(page, 'Portfolio');
      await expect(portfolio.getByRole('table', { name: 'Holdings' })).toContainText('AAPL');
      await page.route('**/api/**', (route) => route.abort());
      await expect(note).toBeVisible({ timeout: 15_000 });
      await expect(note).toContainText('What is on the screen is from before');
      await expect(portfolio.getByRole('table', { name: 'Holdings' })).toContainText('AAPL');
    },
  );

  await demoStep(page, '1996', 'It is back: the note goes away by itself', async () => {
    await page.unroute('**/api/**');
    await expect(note).toHaveCount(0, { timeout: 10_000 });
    await page.getByRole('button', { name: 'Chart', exact: true }).click();
  });
  await clearLedger(page);

  await demoStep(
    page,
    '1997',
    'Create alert: what is wrong is written beside its field, and the date is DD/MM/YYYY',
    async () => {
      await page.keyboard.press('Alt+a');
      const form = page.getByRole('dialog', { name: 'Create alert on AAPL' });
      await expect(
        form.getByRole('textbox', { name: 'Only on (exchange date, optional)' }),
      ).toHaveAttribute('placeholder', 'DD/MM/YYYY');
      await form.getByLabel('Level').fill('');
      await form.getByRole('button', { name: 'Create alert' }).click();
      await expect(form.getByLabel('Level')).toBeFocused();
      await expect(form.getByLabel('Level')).toHaveAccessibleDescription('Enter a number.');
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '1998',
    'The Alerts panel, still empty, has one Create alert button',
    async () => {
      await openTab(page, 'Alerts');
      await expect(
        page
          .getByRole('tabpanel', { name: 'Alerts' })
          .getByRole('button', { name: 'Create alert', exact: true }),
      ).toHaveCount(1);
    },
  );

  await demoStep(
    page,
    '1999',
    'The Desk: only Exits asks for the plan; the steps after it wait for the plan, in grey',
    async () => {
      await openTab(page, 'Desk');
      const desk = page.getByRole('list', { name: 'Desk steps' });
      await expect(desk.getByText('Waits for the plan').first()).toBeVisible();
      await expect(desk.getByText('Draw the plan first')).toHaveCount(1);
    },
  );

  await demoStep(
    page,
    '2000',
    'The Screener: every number on the right, under its header, and the change coloured',
    async () => {
      await openTab(page, 'Screener');
      const screener = page.getByRole('region', { name: 'Screener', exact: true });
      await screener.getByRole('button', { name: 'Run screen' }).click();
      const cell = screener.getByRole('row').filter({ hasText: 'NVDA' }).getByRole('cell').last();
      await expect(cell).toHaveCSS('text-align', 'right');
      await expect(screener.getByRole('columnheader', { name: 'Price' })).toHaveCSS(
        'text-align',
        'right',
      );
    },
  );

  await demoStep(
    page,
    '2001',
    'At 1440 px every button of the top bar is inside the window',
    async () => {
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
      await page.setViewportSize({ width: 1440, height: 900 });
      const box = await page.getByRole('button', { name: 'Take a snapshot' }).boundingBox();
      expect((box?.x ?? 1440) + (box?.width ?? 0)).toBeLessThanOrEqual(1440);
    },
  );
});
