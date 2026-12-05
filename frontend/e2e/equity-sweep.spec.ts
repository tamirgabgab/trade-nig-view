import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
  await page.getByRole('button', { name: 'Show equity compare' }).click();
});

test('Equity sweep: the default run, its results under the chart, a case on the chart', async ({
  page,
}) => {
  const panel = page.getByRole('complementary', { name: 'Watchlist and details' });
  await panel.getByRole('radio', { name: 'Sweep', exact: true }).click();
  // The default: every 5 trading days of the last 5 years, held 24 months, the ESPP's lead.
  await expect(panel.getByRole('combobox', { name: 'Sweep', exact: true })).toHaveValue('t0');
  await expect(panel.getByRole('spinbutton', { name: 'Held months' })).toHaveValue('24');
  await panel.getByRole('button', { name: 'Run sweep' }).click();

  const results = page.getByRole('region', { name: 'Equity sweep results' });
  await expect(results).toContainText('Equity sweep: ESPP − regular, net % by Purchase day');
  await expect(results).toContainText(/Median [+−]?\d/);
  // The purchases of the last 2 years cannot be sold 24 months later yet.
  await expect(results).toContainText(/skipped: no sale bar yet/);
  await expect(results).toContainText(/The purchases overlap: about \d+ of them/);
  await expect(
    results.getByRole('group', { name: /Purchase day against the metric/ }),
  ).toBeVisible();
  await expect(results).not.toContainText('changed since this run');

  // A bin lists its cases; one goes to the chart: the Compare tab at its purchase, read at its sale.
  await results
    .getByRole('button', { name: /cases$/ })
    .first()
    .click();
  const listed = results.getByRole('table', { name: "The bin's cases" });
  const first = listed.getByRole('button').first();
  const text = (await first.innerText()).match(/Bought (\S+), sold (\S+):/);
  if (text === null) throw new Error('no case');
  await first.click();
  await expect(panel.getByRole('radio', { name: 'Compare', exact: true })).toBeChecked();
  await expect(panel.getByRole('textbox', { name: 'Purchase day' })).toHaveValue(
    text[1]?.split('-').reverse().join('/') ?? '',
  );
  await expect(
    panel.getByRole('heading', { name: new RegExp(`^${text[2] ?? ''}:`) }),
  ).toBeVisible();
  await expect(results).not.toContainText('changed since this run');

  // A field the sweep reads marks the results stale; Close puts them away.
  await panel.getByRole('spinbutton', { name: 'Discount %' }).fill('10');
  await panel.getByRole('spinbutton', { name: 'Discount %' }).press('Enter');
  await expect(results).toContainText('the settings changed since this run');
  await results.getByRole('button', { name: 'Close the sweep results' }).click();
  await expect(results).toBeHidden();
});

test('Equity sweep: two parameters on a heatmap, a case by the keyboard', async ({ page }) => {
  const panel = page.getByRole('complementary', { name: 'Watchlist and details' });
  await panel.getByRole('radio', { name: 'Sweep', exact: true }).click();
  await panel.getByRole('combobox', { name: 'Sweep', exact: true }).selectOption('holding');
  await expect(panel.getByText(/Purchase day: pick it on the Compare tab/)).toBeVisible();
  await panel.getByRole('combobox', { name: 'Sweep', exact: true }).selectOption('t0');
  await panel.getByRole('combobox', { name: 'And' }).selectOption('holding');
  await panel.getByRole('spinbutton', { name: 'Sweep step' }).fill('20');
  await panel.getByRole('spinbutton', { name: 'Sweep step' }).press('Enter');
  await panel.getByRole('spinbutton', { name: 'And step' }).fill('6');
  await panel.getByRole('spinbutton', { name: 'And step' }).press('Enter');
  await panel.getByRole('button', { name: 'Run sweep' }).click();

  const results = page.getByRole('region', { name: 'Equity sweep results' });
  const heat = results.getByRole('group', { name: /Purchase day across, Holding \(months\) up/ });
  await expect(heat).toBeVisible();
  await heat.focus();
  await page.keyboard.press('ArrowUp');
  await expect(results.locator('#equity-sweep-readout')).toContainText(/^Bought \S+, sold \S+/);
  await page.keyboard.press('Enter');
  await expect(panel.getByRole('radio', { name: 'Compare', exact: true })).toBeChecked();
  await expect(panel.getByRole('table', { name: 'The three buyers' })).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: test.info().outputPath('equity-sweep.png') });
});
