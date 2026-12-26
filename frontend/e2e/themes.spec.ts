import { expect, test, type Page } from '@playwright/test';

import { freshStart, reload } from './fixtures.ts';

/**
 * ER3 (ADR 0229): High contrast and True black, the theme's own accent, and Follow Windows: the
 * day's or the night's preset by the system's colour scheme, the chart repainted on a switch,
 * nothing saved by it, and the sun/moon picking by hand again.
 */

/** The mean luminance (0-1) of the time axis' top border line, drawn by the chart
 *  (--color-border: light on Paper, dark on Midnight): its fullest row of opaque pixels, which the
 *  labels never fill. A mean over the labels too failed on Windows, whose text is wider (ER7). */
function axisInk(page: Page): Promise<number> {
  return page.getByTestId('chart-canvas').evaluate((box) => {
    const bottom = box.getBoundingClientRect().bottom;
    let best = { n: 0, sum: 0 };
    for (const canvas of box.querySelectorAll('canvas')) {
      const r = canvas.getBoundingClientRect();
      if (r.height > 40 || r.bottom < bottom - 2 || canvas.width === 0) continue;
      const ctx = canvas.getContext('2d');
      if (ctx === null) continue;
      const { data, width, height } = ctx.getImageData(0, 0, canvas.width, canvas.height);
      for (let y = 0; y < height; y++) {
        const row = { n: 0, sum: 0 };
        for (let i = y * width * 4; i < (y + 1) * width * 4; i += 4) {
          if ((data[i + 3] ?? 0) < 230) continue;
          row.sum +=
            (0.2126 * (data[i] ?? 0) + 0.7152 * (data[i + 1] ?? 0) + 0.0722 * (data[i + 2] ?? 0)) /
            255;
          row.n++;
        }
        if (row.n > best.n) best = row;
      }
    }
    return best.n === 0 ? Number.NaN : best.sum / best.n;
  });
}

const cssVar = (page: Page, name: string) =>
  page.evaluate((v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim(), name);

async function appearance(page: Page) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Appearance' }).click();
  return dialog;
}

test('High contrast, True black and the theme’s own accent', async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const html = page.locator('html');
  await expect(html).toHaveAttribute('data-accent', 'theme');
  const dialog = await appearance(page);
  const themes = dialog.getByRole('group', { name: 'Theme' });

  await themes.locator('label', { hasText: 'High contrast' }).click();
  await expect(html).toHaveAttribute('data-theme', 'contrast');
  expect(await cssVar(page, '--color-text')).toBe('#f7f7f7');
  await themes.locator('label', { hasText: 'True black' }).click();
  await expect(html).toHaveAttribute('data-theme', 'black');
  expect(await cssVar(page, '--color-surface')).toMatch(/^#000(000)?$/);
  await expect
    .poll(() =>
      page.getByTestId('chart-backdrop').evaluate((el) => getComputedStyle(el).backgroundColor),
    )
    .toBe('rgb(0, 0, 0)');

  // The theme's own accent: amber on Amber terminal, terracotta on Paper, and its swatch says so.
  const accents = dialog.getByRole('group', { name: 'Accent' });
  await expect(accents.getByRole('radio', { name: "Theme's own" })).toBeChecked();
  await themes.locator('label', { hasText: 'Amber terminal' }).click();
  expect(await cssVar(page, '--color-accent')).toBe('#e69500');
  await themes.locator('label', { hasText: 'Paper' }).click();
  expect(await cssVar(page, '--color-accent')).toBe('#b5532a');
  await accents.locator('label', { hasText: 'Blue' }).click();
  expect(await cssVar(page, '--color-accent')).toBe('#2962ff');
});

test('Follow Windows: the day’s preset in a light system, the night’s in a dark one', async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const html = page.locator('html');
  const dialog = await appearance(page);
  await dialog.getByLabel('By day').selectOption('paper');
  await dialog.getByLabel('At night').selectOption('midnight');
  await dialog.getByRole('checkbox', { name: 'Follow Windows' }).check();
  await expect(html).toHaveAttribute('data-theme', 'paper');
  await expect(dialog.getByText('Windows is light now: Paper.')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect.poll(() => axisInk(page)).toBeGreaterThan(0.6);

  // Windows goes dark: Midnight, the chart's own labels repainted light, and nothing saved.
  type Saved = {
    revision: number;
    settings: { appearance: { theme: string; follow_system: boolean; night_theme: string } };
  };
  const read = async () => (await (await page.request.get('/api/settings')).json()) as Saved;
  await expect.poll(async () => (await read()).settings.appearance.follow_system).toBe(true);
  const saved = await read();
  expect(saved.settings.appearance).toMatchObject({ theme: 'dark', night_theme: 'midnight' });
  await page.emulateMedia({ colorScheme: 'dark' });
  await expect(html).toHaveAttribute('data-theme', 'midnight');
  await expect.poll(() => axisInk(page)).toBeLessThan(0.3);
  await page.waitForTimeout(500);
  expect((await read()).revision).toBe(saved.revision);

  // The sun/moon picks the other family's preset by hand: following stops, kept on a reload.
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('Control+k');
  await page.keyboard.type('light theme');
  await page.keyboard.press('Enter');
  await expect(html).toHaveAttribute('data-theme', 'paper');
  await page.emulateMedia({ colorScheme: 'light' });
  await page.emulateMedia({ colorScheme: 'dark' });
  await expect(html).toHaveAttribute('data-theme', 'paper');
  await reload(page); // the palette's Back would cut it off
  await expect(html).toHaveAttribute('data-theme', 'paper');
  await expect(
    (await appearance(page)).getByRole('checkbox', { name: 'Follow Windows' }),
  ).not.toBeChecked();
});
