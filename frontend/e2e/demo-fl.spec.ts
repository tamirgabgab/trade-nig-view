import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { dailyRows, freshStart, openTab, present, price } from './fixtures.ts';

/**
 * Phase FL's demo (OP3; FL1, ADR 0245): the round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos FL` records it.
 */

test.afterEach(saveDemo);

test('one name for a symbol, and one menu for it in every list', async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');

  await demoStep(
    page,
    '1938',
    'Today › Movers: SPX and BTC by their short names, the company in full, a line of 20 closes',
    async () => {
      await page.getByRole('button', { name: 'Open today' }).click();
      const movers = page
        .getByRole('region', { name: 'Today' })
        .getByRole('group', { name: /^Movers · / });
      const nvidia = movers.getByRole('button', { name: /^NVDA/ });
      await expect(nvidia).toContainText('NVIDIA');
      await expect(nvidia.locator('svg path, svg polyline').first()).toBeVisible();
      await expect(movers.getByRole('button', { name: /^SPX/ })).toBeVisible();
      await expect(movers.getByRole('button', { name: /^BTC/ })).toBeVisible();
      await expect(movers).not.toContainText('^GSPC');
      await expect(movers).not.toContainText('BTC-USD');
    },
  );

  await demoStep(
    page,
    '1939',
    'Markets: a right-click on a mover puts it beside the chart',
    async () => {
      await page.getByRole('button', { name: 'Markets', exact: true }).click();
      const movers = page.getByRole('region', { name: 'Movers' });
      await movers.getByRole('radio', { name: 'Down' }).check();
      await movers.getByRole('button', { name: 'MSFT', exact: true }).click({ button: 'right' });
      const menu = page.getByRole('menu', { name: 'Symbol' });
      await menu.getByRole('menuitem', { name: 'Open beside the chart' }).click();
      await expect(page.getByRole('group', { name: /^Chart 2: .*\(active\)$/ })).toContainText(
        'MSFT',
      );
      await expect(page.getByRole('group', { name: /^Chart 1: / })).toContainText('AAPL');
    },
  );

  await demoStep(
    page,
    '1940',
    'An alert on a symbol from any list, over the page: its own last price as the level',
    async () => {
      await page.getByRole('button', { name: 'Markets', exact: true }).click();
      await page
        .getByRole('region', { name: 'Movers' })
        .getByRole('button', { name: 'JPM', exact: true })
        .click({ button: 'right' });
      await page.getByRole('menuitem', { name: 'Create alert…' }).click();
      const form = page.getByRole('dialog', { name: 'Create alert on JPM' });
      const last = present(dailyRows('JPM.csv').at(-1), 'JPM bars').close;
      await expect(form.getByLabel('Level')).toHaveValue(price(last));
      await expect(page).toHaveURL(/#\/markets/);
      await page.keyboard.press('Escape');
      await expect(form).toBeHidden();
    },
  );
});

test('through the watchlist from the keyboard', async ({ page }) => {
  await freshStart(page);
  const legend = page.getByLabel('Price legend');
  await expect(legend).toContainText('Apple Inc.');

  await demoStep(
    page,
    '1941',
    'Space goes to the next symbol of the watchlist and the chart follows; Shift+Space goes back',
    async () => {
      await page.getByTestId('chart-canvas').click();
      await page.keyboard.press('Space');
      await expect(legend).toContainText('NVIDIA');
      await page.keyboard.press('Space');
      await expect(legend).toContainText('Microsoft');
      await page.keyboard.press('Shift+Space');
      await expect(legend).toContainText('NVIDIA');
    },
  );

  await demoStep(page, '1942', 'One Ctrl+Z goes back to where the run began', async () => {
    await page.keyboard.press('Control+z');
    await expect(legend).toContainText('Apple Inc.');
  });
});

test('ChartLab as a window: its title, a page on a second screen, the last commands', async ({
  page,
  context,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');

  await demoStep(
    page,
    '1943',
    'The window’s title: the symbol, its price and the day’s change; on a page, the page’s name',
    async () => {
      const last = present(dailyRows('AAPL.csv').at(-1), 'AAPL bars').close;
      await expect
        .poll(() => page.title())
        .toMatch(new RegExp(`^AAPL ${price(last).replace('.', '\\.')} [+−][\\d.]+% · ChartLab$`));
      await openTab(page, 'Portfolio');
      await expect(page).toHaveTitle('Portfolio · ChartLab');
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
    },
  );

  await demoStep(
    page,
    '1944',
    'Ctrl+K › Open markets in a new window: a page for the second screen, the chart where it was',
    async () => {
      await page.keyboard.press('Control+k');
      await page.keyboard.type('markets in a new window');
      const opened = context.waitForEvent('page');
      await page.keyboard.press('Enter');
      const second = await opened;
      await expect(second.getByRole('region', { name: 'Markets' })).toBeVisible();
      await expect(second).toHaveTitle('Markets · ChartLab');
      await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
      await second.close();
    },
  );

  await demoStep(
    page,
    '1945',
    'Ctrl+K opens on Recent: the last commands, before anything is typed',
    async () => {
      await page.keyboard.press('Control+k');
      const palette = page.getByRole('dialog', { name: 'Command palette' });
      await expect(palette.getByRole('option').first()).toContainText('in a new window');
      await page.keyboard.press('Escape');
    },
  );
});

test('a rule row, the Screener’s header, and Settings that say what was changed', async ({
  page,
}) => {
  await freshStart(page);
  await openTab(page, 'Screener');
  const screener = page.getByRole('region', { name: 'Screener' });

  await demoStep(
    page,
    '1946',
    'A rule row in two parts, its remove button always at its end; “stays true until”',
    async () => {
      const row = screener.getByRole('group', { name: 'Row 1.1' });
      await row
        .getByRole('combobox', { name: 'Row 1.1: left', exact: true })
        .selectOption('RSI · RSI');
      await row.getByRole('combobox', { name: 'Row 1.1: operator' }).selectOption('<');
      await row.getByRole('spinbutton', { name: 'Value' }).fill('30');
      await row.getByRole('spinbutton', { name: 'Value' }).press('Tab');
      await row.getByRole('checkbox', { name: 'Row 1.1: stays true until' }).check();
      await expect(row.getByRole('spinbutton', { name: 'Row 1.1: until value' })).toBeVisible();
      const [first, remove] = await Promise.all([
        row.getByRole('combobox', { name: 'Row 1.1: left', exact: true }).boundingBox(),
        row.getByRole('button', { name: /^Remove/ }).boundingBox(),
      ]);
      expect(Math.abs((first?.y ?? 0) - (remove?.y ?? 99))).toBeLessThan(8);
    },
  );

  await demoStep(
    page,
    '1947',
    'The Screener’s header: Rename and Delete of a saved screen in one menu',
    async () => {
      await screener.getByRole('textbox', { name: 'Screen name' }).fill('Oversold');
      await screener.getByRole('button', { name: 'Save screen' }).click();
      await expect(page.getByText('Saved Oversold.')).toBeVisible();
      await screener.getByRole('button', { name: 'Saved screen actions' }).click();
      await page.getByRole('menuitem', { name: 'Delete “Oversold”' }).click();
      await expect(page.getByRole('button', { name: 'Undo' })).toBeVisible();
    },
  );

  await demoStep(
    page,
    '1948',
    'Settings: headings over the sections, and a dot beside one that differs from the defaults',
    async () => {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      const dialog = page.getByRole('dialog', { name: 'Settings' });
      await dialog.getByRole('tab', { name: 'Appearance' }).click();
      await expect(dialog.getByText('Automation', { exact: true })).toBeVisible();
      await dialog.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
      await expect(
        dialog.getByText('1 setting here differs from the app’s defaults.'),
      ).toBeVisible();
    },
  );

  await demoStep(
    page,
    '1949',
    'Changed only: each changed setting with its own Reset, and Undo',
    async () => {
      const dialog = page.getByRole('dialog', { name: 'Settings' });
      await dialog.getByRole('checkbox', { name: 'Changed only' }).check();
      await dialog.getByRole('button', { name: 'Reset Density' }).click();
      await expect(dialog.getByText('Every setting is at the app’s default.')).toBeVisible();
      await page.getByRole('button', { name: 'Undo' }).click();
      await expect(dialog.getByRole('button', { name: 'Reset Density' })).toBeVisible();
      await dialog.getByRole('button', { name: 'Reset Density' }).click();
      await page.keyboard.press('Escape');
    },
  );
});

test('Sectors’ tabs in groups, and a term’s definition where it stands', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const sectors = page.getByRole('region', { name: 'Sectors', exact: true });

  await demoStep(page, '1950', 'Sectors: Quant and Studies over the last six tabs', async () => {
    const tabs = sectors.getByRole('tablist', { name: 'Sector research' });
    await expect(tabs.getByText('Quant', { exact: true })).toBeVisible();
    await expect(tabs.getByText('Studies', { exact: true })).toBeVisible();
    await expect(tabs.getByRole('tab')).toHaveCount(12); // the research agent is in Agents (BT5)
  });

  await demoStep(
    page,
    '1951',
    'Residuals: the pointer on “Half-life” shows the glossary’s definition',
    async () => {
      await sectors.getByRole('tab', { name: 'Residuals' }).click();
      const term = sectors.getByRole('link', { name: 'Half-life' });
      await term.hover();
      await expect(page.getByRole('tooltip').filter({ hasText: /half/i })).toBeVisible();
    },
  );
});
