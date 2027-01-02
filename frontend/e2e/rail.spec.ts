import { expect, test, type Page } from '@playwright/test';

import { expectAccessible, freshStart, reload } from './fixtures.ts';

/**
 * UT2 (ADR 0182): the right rail with names and pinned buttons, More tabs at its foot, and the
 * views' cross-fade. Each test starts from the default rail (freshStart forgets the settings).
 */

const rail = (page: Page) => page.getByRole('toolbar', { name: 'Sidebar widgets' });

/** The rail's height fits its buttons, More tabs is on screen and the page does not scroll. */
async function fits(page: Page): Promise<void> {
  const more = rail(page).getByRole('button', { name: 'More tabs' });
  await expect(more).toBeInViewport({ ratio: 1 });
  expect(
    await page.evaluate(() => {
      const scroll = document.querySelector('#sidebar-rail > div');
      const html = document.documentElement;
      return {
        rail: scroll === null ? -1 : scroll.scrollHeight - scroll.clientHeight,
        page: Math.max(html.scrollHeight - html.clientHeight, html.scrollWidth - html.clientWidth),
      };
    }),
  ).toEqual({ rail: 0, page: 0 });
}

test('the default rail fits 1280×800 and 960×700 with More tabs on screen', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await freshStart(page);
  await expect(rail(page).getByRole('button', { name: 'Show risk' })).toHaveCount(0);
  await fits(page);
  await page.setViewportSize({ width: 960, height: 700 });
  await fits(page);
});

test('More tabs opens an unpinned tab and says it is open', async ({ page }) => {
  await freshStart(page);
  const more = rail(page).getByRole('button', { name: 'More tabs' });
  await more.click();
  await page
    .getByRole('menu', { name: 'More tabs' })
    .getByRole('menuitemcheckbox', { name: 'Risk' })
    .click();
  await expect(page.getByRole('region', { name: 'Risk' })).toBeVisible();
  await expect(more).toHaveAttribute('data-active', '');
  await more.click();
  await expectAccessible(page, 'More tabs');
  await page.keyboard.press('Escape');
  await more.click();
  await page.getByRole('menuitem', { name: 'Screener' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Screener' })).toBeVisible();
});

test('the names and the pins are kept in app.db across a reload', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await freshStart(page);
  const chart = page.getByTestId('chart-canvas');
  const narrow = (await chart.boundingBox())?.width ?? 0;
  await rail(page).getByRole('button', { name: 'Show names' }).click();
  await expect(rail(page)).toHaveAttribute('data-names', '');
  await expect(
    rail(page).getByRole('button', { name: 'Show alerts' }).getByText('Alerts', { exact: true }),
  ).toBeVisible();
  // The chart narrows beside the wider rail instead of being covered.
  await expect.poll(async () => (await chart.boundingBox())?.width ?? 0).toBeLessThan(narrow - 100);
  await expectAccessible(page, 'the rail with names');

  await rail(page).getByRole('button', { name: 'Show news' }).click({ button: 'right' });
  const menu = page.getByRole('menu', { name: 'Rail buttons' });
  await menu.getByRole('menuitemcheckbox', { name: 'Risk' }).click();
  await menu.getByRole('menuitemcheckbox', { name: 'News' }).click();
  await page.keyboard.press('Escape');
  await expect
    .poll(async () => {
      const doc = (await (await page.request.get('/api/settings')).json()) as {
        settings: { general: { rail: { names: boolean; pinned: string[] } } };
      };
      return doc.settings.general.rail;
    })
    .toEqual({
      names: true,
      pinned: [
        'watchlist',
        'data',
        'alerts',
        'tradeplan',
        'strategy',
        'chat',
        'learn',
        'today',
        'portfolio',
        'calendar',
        'risk',
      ],
    });
  // A browser with nothing stored reads them back from app.db.
  await page.evaluate(() => {
    localStorage.clear();
  });
  await reload(page);
  await expect(rail(page)).toHaveAttribute('data-names', '');
  await expect(rail(page).getByRole('button', { name: 'Show risk' })).toBeVisible();
  await expect(rail(page).getByRole('button', { name: 'Show news' })).toHaveCount(0);
});

test('a view change cross-fades, except under reduced motion', async ({ page }) => {
  await page.addInitScript(() => {
    const start = document.startViewTransition.bind(document);
    (window as unknown as { fades: number }).fades = 0;
    document.startViewTransition = (update) => {
      (window as unknown as { fades: number }).fades += 1;
      return start(update);
    };
  });
  await freshStart(page);
  const views = page.getByRole('navigation', { name: 'Views' });
  const fades = () => page.evaluate(() => (window as unknown as { fades: number }).fades);
  await views.getByRole('button', { name: 'Planner', exact: true }).click();
  await expect.poll(fades).toBe(1);
  await views.getByRole('button', { name: 'Chart', exact: true }).click();
  expect(await fades()).toBe(2);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await views.getByRole('button', { name: 'Agents', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Agents' }).first()).toBeVisible();
  expect(await fades()).toBe(2);
  await page.emulateMedia({ reducedMotion: null });
});
