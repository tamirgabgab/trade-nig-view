import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

// LP6 (ADR 0155): a named template of the chart's indicators, saved from the Indicators dialog
// and applied from the command palette with their params and colours.

const indicators = (page: Page) => page.getByRole('list', { name: 'Indicators on the chart' });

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

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');
});

test('save two indicators as a template, remove them, apply it from the palette', async ({
  page,
}) => {
  await addIndicator(page, 'ema', 'Exponential Moving Average');
  await indicators(page).getByRole('button', { name: 'Edit settings: EMA 9' }).click();
  const panel = page.getByRole('dialog', { name: /EMA/ });
  await panel.getByRole('spinbutton', { name: 'Length' }).fill('50');
  await panel.getByLabel('EMA colour').fill('#ff0000');
  await panel.getByRole('button', { name: 'Close', exact: true }).click();
  await addIndicator(page, 'rsi', 'Relative Strength Index');
  await expect(indicators(page)).toContainText('EMA 50');
  await expect(page.getByRole('button', { name: 'Edit settings: RSI 14' })).toBeVisible();

  // Save as template, from the Indicators dialog's Templates group.
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await dialog.getByRole('button', { name: /^Templates/ }).click();
  await expect(dialog).toContainText('No templates yet');
  await dialog.getByRole('button', { name: 'Save as template…' }).click();
  const naming = page.getByRole('dialog', { name: 'Save as template' });
  await naming.getByLabel('Template name').fill('Swing setup');
  await naming.getByRole('button', { name: 'Save template' }).click();
  await expect(page.getByText('Saved template “Swing setup” (2 indicators).')).toBeVisible();

  // Remove both.
  await page.getByRole('button', { name: 'Remove EMA 50' }).click();
  await page.getByRole('button', { name: 'Remove RSI 14' }).click();
  await expect(indicators(page)).toBeHidden();
  await expect(page.getByRole('button', { name: 'Edit settings: RSI 14' })).toBeHidden();

  // Apply from the palette: both come back, with their params and colour.
  await page.keyboard.press('Control+k');
  const palette = page.getByRole('dialog', { name: 'Command palette' });
  await page.keyboard.type('apply template swing setup (replace)');
  await expect(palette.getByRole('option').first()).toContainText(
    'Apply template: Swing setup (Replace)',
  );
  await page.keyboard.press('Enter');
  await expect(page.getByText('Applied “Swing setup” (Replace): 2 indicators.')).toBeVisible();
  await page.mouse.move(0, 0);
  await expect(indicators(page)).toContainText('EMA 50');
  await expect(page.getByRole('button', { name: 'Edit settings: RSI 14' })).toBeVisible();
  await indicators(page).getByRole('button', { name: 'Edit settings: EMA 50' }).click();
  await expect(page.getByRole('dialog', { name: /EMA/ }).getByLabel('EMA colour')).toHaveValue(
    '#ff0000',
  );
});

test('Add skips what is on the chart, and the template is listed in the dialog', async ({
  page,
}) => {
  await addIndicator(page, 'ema', 'Exponential Moving Average');
  const item = (id: string, params: Record<string, unknown>) => ({ id, version: 1, params });
  const specs = (await (await page.request.get('/api/indicators')).json()) as {
    id: string;
    params: { name: string; default: unknown }[];
  }[];
  const full = (id: string) =>
    Object.fromEntries(
      (specs.find((s) => s.id === id)?.params ?? []).map((p) => [p.name, p.default]),
    );
  const saved = await page.request.put('/api/templates/Two', {
    data: { revision: 0, items: [item('ema', full('ema')), item('sma', full('sma'))] },
  });
  expect(saved.ok()).toBe(true);
  await reload(page); // the app read the templates when it opened

  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await dialog.getByRole('button', { name: /^Templates/ }).click();
  await expect(dialog.getByRole('option', { name: /Two/ })).toContainText('EMA 9, SMA 9');
  await dialog.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(
    page.getByText('Applied “Two” (Add): 1 indicator. 1 already on the chart, skipped.'),
  ).toBeVisible();
  await page.mouse.move(0, 0);
  await expect(indicators(page).getByRole('listitem')).toHaveCount(2);
});
