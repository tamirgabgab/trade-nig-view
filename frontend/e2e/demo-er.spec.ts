import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';
import {
  backdrop,
  BAND,
  expectTapeInBand,
  geometry,
  ticker,
  toTrend,
  topTint,
} from './backdropPixels.ts';

/**
 * Phase ER's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos ER` records it.
 */

test.afterEach(saveDemo);

test('one selected state: filled, no frame (ER0)', async ({ page }) => {
  await freshStart(page);
  await page.goto('/#/markets');
  const current = page.getByRole('navigation', { name: 'Views' }).getByRole('button', {
    name: 'Markets',
  });
  await expect(current).toHaveAttribute('aria-current', 'page');

  await demoStep(
    page,
    '1760',
    'Markets › Movers: the chosen segment is filled like the current view, with no frame',
    async () => {
      const chosen = page
        .getByRole('region', { name: 'Movers' })
        .getByRole('radio', { name: 'US', exact: true });
      await expect(chosen).toBeChecked();
      // Once the fades are over: the view switch's button eases its fill in (--duration-fast).
      const look = async (el: Element) => {
        await Promise.all(el.getAnimations().map((a) => a.finished));
        const style = getComputedStyle(el);
        return { fill: style.backgroundColor, frame: style.borderTopColor };
      };
      const segment = await chosen.evaluate(look);
      expect(segment.frame).toBe('rgba(0, 0, 0, 0)');
      expect(segment.fill).toBe((await current.evaluate(look)).fill);
    },
  );
});

test('the chart backgrounds fixed: the tape in its band, one per grid, Ghost said decorative (ER1)', async ({
  page,
}) => {
  await freshStart(page);
  await ticker(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();

  await demoStep(
    page,
    '1777',
    'Ticker tape: the watchlist runs in a band under the volume, cut before the price scale',
    async () => {
      await expectTapeInBand(page.locator('main'));
    },
  );

  await demoStep(
    page,
    '1778',
    'Four charts: one tape, on the active chart, and it moves with it',
    async () => {
      await page.getByRole('button', { name: /^Chart grid: / }).click();
      await page.getByRole('menuitemradio', { name: 'Four charts' }).click();
      const chart = (n: number) =>
        page.getByRole('group', { name: new RegExp(`^Chart ${String(n)}:`) });
      await expectTapeInBand(chart(1));
      await chart(3).getByTestId('chart-canvas').click();
      await expectTapeInBand(chart(3));
      await expect.poll(async () => (await geometry(chart(1), BAND)).tape).toBeNull();
    },
  );

  await demoStep(
    page,
    '1779',
    'Settings › Appearance: Ghost history is said to be decorative, not on the time axis',
    async () => {
      await page.getByRole('button', { name: 'Settings' }).click();
      await page.getByRole('tab', { name: 'Appearance' }).click();
      await page.getByRole('radio', { name: 'Ghost history' }).check();
      await expect(
        page.getByText('Decorative: the whole history, not on the time axis.'),
      ).toBeVisible();
    },
  );
});

test('the backgrounds as tiles by kind, four patterns, and Regime behind the bars (ER2)', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();

  await demoStep(
    page,
    '1795',
    'Settings › Appearance › Chart background: tiles by kind, and a click on Blueprint draws it at once',
    async () => {
      await page.getByRole('button', { name: 'Settings' }).click();
      await page.getByRole('tab', { name: 'Appearance' }).click();
      const gallery = page.getByRole('group', { name: 'Chart background' });
      await gallery.scrollIntoViewIfNeeded();
      await gallery.getByRole('radio', { name: 'Blueprint' }).check();
      await expect(page.getByTestId('chart-backdrop')).toHaveAttribute(
        'data-backdrop',
        'blueprint',
      );
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '1796',
    'Regime as the background: the trend of mid-2023 tinted blue behind the bars, nothing in the legend',
    async () => {
      await backdrop(page, 'regime');
      await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
      await toTrend(page);
      await expect.poll(async () => (await topTint(page.locator('main'))).run).toBeGreaterThan(100);
      await expect(page.getByText(/^Regime \d+/)).toHaveCount(0);
    },
  );
});

test('two presets, the theme’s own accent, and Follow Windows (ER3)', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const html = page.locator('html');

  await demoStep(
    page,
    '1817',
    'Settings › Appearance › Theme: High contrast, then True black (black panels); Paper takes its own terracotta accent',
    async () => {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      const dialog = page.getByRole('dialog', { name: 'Settings' });
      await dialog.getByRole('tab', { name: 'Appearance' }).click();
      const themes = dialog.getByRole('group', { name: 'Theme' });
      await themes.locator('label', { hasText: 'High contrast' }).click();
      await expect(html).toHaveAttribute('data-theme', 'contrast');
      await themes.locator('label', { hasText: 'True black' }).click();
      await expect(html).toHaveAttribute('data-theme', 'black');
      await themes.locator('label', { hasText: 'Paper' }).click();
      await expect(html).toHaveAttribute('data-theme', 'paper');
      await expect(html).toHaveAttribute('data-accent', 'theme');
    },
  );

  await demoStep(
    page,
    '1818',
    'Follow Windows on, Midnight at night: Windows goes dark and the app and the chart follow; light again, Paper',
    async () => {
      const dialog = page.getByRole('dialog', { name: 'Settings' });
      await dialog.getByLabel('At night').selectOption('midnight');
      await dialog.getByLabel('By day').selectOption('paper');
      await dialog.getByRole('checkbox', { name: 'Follow Windows' }).check();
      await page.keyboard.press('Escape');
      await page.emulateMedia({ colorScheme: 'dark' });
      await expect(html).toHaveAttribute('data-theme', 'midnight');
      await page.emulateMedia({ colorScheme: 'light' });
      await expect(html).toHaveAttribute('data-theme', 'paper');
    },
  );
});

test('where am I: the page chip, the pages empty, Today folded (ER4)', async ({ page }) => {
  await freshStart(page);
  /** How far down its page an element's middle is, 0 at the page's top and 1 at its bottom. */
  const down = async (region: string, text: RegExp) => {
    const box = await page.getByRole('region', { name: region, exact: true }).boundingBox();
    const it = await page
      .getByRole('region', { name: region, exact: true })
      .getByText(text)
      .boundingBox();
    if (box === null || it === null) throw new Error(`${region} is not shown`);
    return (it.y + it.height / 2 - box.y) / box.height;
  };

  await demoStep(
    page,
    '1828',
    'Watch board (Alt+Shift+8): its chip after the views, and the empty board in the middle under a sketch of rows',
    async () => {
      await page.keyboard.press('Alt+Shift+8');
      await expect(page.getByRole('button', { name: 'Page: Watch board' })).toBeVisible();
      await expect.poll(() => down('Watch board', /No active watchers/)).toBeGreaterThan(0.4);
    },
  );

  await demoStep(
    page,
    '1829',
    "The chip's menu goes to Portfolio, whose empty state stands in the middle the same way",
    async () => {
      await page.getByRole('button', { name: 'Page: Watch board' }).click();
      await page.getByRole('menuitemradio', { name: 'Portfolio' }).click();
      await expect(page.getByRole('button', { name: 'Page: Portfolio' })).toBeVisible();
      await expect.poll(() => down('Portfolio', /Your real portfolio/)).toBeGreaterThan(0.4);
    },
  );

  await demoStep(
    page,
    '1830',
    'Today: the blocks with something new first, then one line "Nothing new in:" whose names open their places',
    async () => {
      await page.getByRole('button', { name: 'Page: Portfolio' }).click();
      await page.getByRole('menuitemradio', { name: 'Today' }).click();
      const today = page.getByRole('region', { name: 'Today', exact: true });
      const quiet = today.getByText(/^Nothing new in:/);
      await expect(quiet).toBeVisible();
      await expect(today.getByRole('group', { name: /· 0$/ })).toHaveCount(0);
      await quiet.getByRole('button').first().click();
      await expect(today).toBeHidden();
    },
  );
});
