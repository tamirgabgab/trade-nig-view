/**
 * My indicators and drawing tools (DEF10, ADR 0139): Save as my default on an indicator's and a
 * drawing's settings, a new one opens with those values, a saved layout and what is on the chart
 * do not move, Settings › Indicators & drawings lists them, and it fits at 375 px.
 */
import { expect, test, type Page } from '@playwright/test';

import { clearDrawings, freshStart, reload } from './fixtures.ts';

const indicators = (page: Page) => page.getByRole('list', { name: 'Indicators' }).first();

const LAYOUT = {
  revision: 0,
  charts: [
    {
      symbol: 'AAPL',
      interval: '1D',
      chart_type: 'candles',
      scale_mode: 'normal',
      indicators: [{ uid: 'ema-1', id: 'ema', params: { length: 9 } }],
    },
  ],
};

async function addEma(page: Page) {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type('ema');
  await expect(dialog.getByRole('option').first()).toContainText('Exponential Moving Average');
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  await page.mouse.move(0, 0);
}

test.beforeEach(async ({ page }) => {
  await clearDrawings(page);
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
  // The bars too, as drawings.spec: a click before them draws nothing.
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('an indicator: Save as my default, a new one opens with it; a saved layout keeps its own', async ({
  page,
}) => {
  const put = await page.request.put('/api/layouts/def10-e2e', { data: LAYOUT });
  expect(put.ok()).toBe(true);
  const layoutBefore = (await (await page.request.get('/api/layouts/def10-e2e')).json()) as {
    charts: unknown;
  };

  await addEma(page);
  const row = indicators(page).getByRole('listitem').first();
  await row.getByRole('button', { name: 'Edit settings: EMA 9' }).click();
  const panel = page.getByRole('dialog', { name: /EMA/ });
  await panel.getByRole('spinbutton', { name: 'Length' }).fill('20');
  await expect(row).toContainText('EMA 20');
  await panel.getByRole('button', { name: 'Save as my default' }).click();
  await expect(page.getByRole('status').filter({ hasText: /my default/i })).toBeVisible();
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { my_defaults: { indicators: Record<string, { params: object }> } };
      };
      return doc.settings.my_defaults.indicators['ema']?.params;
    })
    .toEqual({ length: 20 });
  // Reset to app default, then Undo: the indicator and its fields come back to 20.
  const length = panel.getByRole('spinbutton', { name: 'Length' });
  await panel.getByRole('button', { name: 'Reset to app default' }).click();
  await expect(length).toHaveValue('9');
  await page
    .getByRole('status')
    .filter({ hasText: 'Back to the app’s default' })
    .getByRole('button', { name: 'Undo' })
    .click();
  await expect(row).toContainText('EMA 20');
  await expect(length).toHaveValue('20');
  await panel.getByRole('button', { name: 'Close', exact: true }).click();

  // A second EMA opens with my default; the saved layout has not moved.
  await addEma(page);
  await expect(indicators(page).getByRole('listitem')).toHaveCount(2);
  await expect(indicators(page).getByRole('listitem').nth(1)).toContainText('EMA 20');
  const layoutAfter = (await (await page.request.get('/api/layouts/def10-e2e')).json()) as {
    charts: unknown;
  };
  expect(layoutAfter.charts).toEqual(layoutBefore.charts);

  // A browser with nothing stored still has it (app.db), and Settings lists it.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Indicators & drawings' }).click();
  await expect(
    settings.getByRole('spinbutton', { name: 'Exponential Moving Average Length' }),
  ).toHaveValue('20');
  await settings
    .getByRole('button', { name: 'Delete my default: Exponential Moving Average' })
    .click();
  await expect(settings.getByText(/Nothing saved yet. On an indicator/)).toBeVisible();
});

test('a drawing: Save as my default, the next one of that tool takes its look', async ({
  page,
}) => {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const saved = async () =>
    (
      (await (await page.request.get('/api/drawings/AAPL')).json()) as {
        drawings: { style: { line_width: number; line_style: string } }[];
      }
    ).drawings.map((d) => d.style);
  const draw = async (y: number) => {
    // As drawings.spec: the tool armed first, the drawing finished (its toolbar) before going on.
    await page.keyboard.press('Alt+t');
    await expect(page.getByRole('button', { name: 'Trend line', exact: true })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await page.mouse.click(box.x + 200, box.y + y);
    await page.mouse.move(box.x + 500, box.y + y - 100, { steps: 4 });
    await page.mouse.click(box.x + 500, box.y + y - 100);
    await expect(page.getByRole('toolbar', { name: 'Trend line toolbar' })).toBeVisible();
    await page.keyboard.press('Escape');
  };

  await draw(300);
  await expect.poll(async () => (await saved()).length).toBe(1);
  await page.mouse.dblclick(box.x + 350, box.y + 250);
  const panel = page.getByRole('dialog', { name: 'Trend line' });
  await panel.getByLabel('Line width').selectOption('3');
  await panel.getByLabel('Line style').selectOption('dashed');
  await panel.getByRole('button', { name: 'Save as my default' }).click();
  await panel.getByRole('button', { name: 'Close', exact: true }).click();

  await draw(400);
  await expect.poll(async () => (await saved()).length).toBe(2);
  expect((await saved())[1]).toMatchObject({ line_width: 3, line_style: 'dashed' });
});

test('at 375 px, Comfortable and 140% text, Indicators & drawings fits: nothing sticks out', async ({
  page,
}) => {
  await page.request.put('/api/settings', {
    data: {
      revision: 0,
      settings: {
        my_defaults: {
          indicators: { ema: { params: { length: 20 } } },
          drawings: {
            rectangle: { line_color: '#123456', line_width: 3, line_style: 'dotted', fill: false },
          },
        },
      },
    },
  });
  await reload(page);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Appearance' }).click();
  await dialog.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await dialog.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  await dialog.getByRole('tab', { name: 'Indicators & drawings' }).click();
  await expect(dialog.getByRole('button', { name: 'Delete my default: Rectangle' })).toBeVisible();
  await expect
    .poll(() =>
      dialog.evaluate((el) =>
        [...el.querySelectorAll('select, input, button, label, p, li, legend')]
          .filter((e) => e.getBoundingClientRect().right > window.innerWidth + 1)
          .map((e) => `${e.tagName} ${e.textContent}`),
      ),
    )
    .toEqual([]);
});
