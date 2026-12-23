import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';
import {
  backdrop,
  BAND,
  chartInk,
  expectTapeInBand,
  geometry,
  snapshotOverBackground,
  ticker,
  toTrend,
  topTint,
} from './backdropPixels.ts';

/**
 * Phase ER's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos ER` records it.
 */

test.afterEach(saveDemo);

// Terminal mode's tokens (tokens.css) and Dark's gain and loss colours.
const [bright, dim, green] = ['#ffc04d', '#8f6b2e', '#089981'];

/** Bright and dim amber candles on the chart and none green: Terminal mode's pane. Polled, as the
 *  pane is redrawn after the switch and is blank for a moment. */
async function amberOnly(page: Page): Promise<boolean> {
  const [up = 0, down = 0, rest = 0] = await chartInk(page, [bright, dim, green]);
  return up > 200 && down > 200 && rest === 0;
}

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

test("the chart's extras: its own background, the snapshot with it, the replay's date (ER5)", async ({
  page,
}) => {
  await freshStart(page);
  // The camera button is in the bar from 1440 px; a still background for the pixels.
  await page.setViewportSize({ width: 1440, height: 800 });
  await backdrop(page, 'topo', 'reduced');
  const chart = (n: number) =>
    page.getByRole('group', { name: new RegExp(`^Chart ${String(n)}: `) });
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();

  await demoStep(
    page,
    '1858',
    'Right-click the chart › Background of this chart… › Dots: this chart only, kept in its layout',
    async () => {
      await page
        .getByTestId('chart-canvas')
        .click({ button: 'right', position: { x: 300, y: 200 } });
      await page.getByRole('menuitem', { name: 'Background of this chart…' }).click();
      const dialog = page.getByRole('dialog', { name: /^Background · AAPL/ });
      await expect(dialog.getByRole('radio', { name: 'As in Settings' })).toBeChecked();
      await dialog.getByRole('radio', { name: 'Dots' }).check();
      await expect(page.getByTestId('chart-backdrop')).toHaveAttribute('data-backdrop', 'dots');
      await page.keyboard.press('Escape');
      await expect
        .poll(async () => {
          const saved = await page.request.get('/api/layouts/Unnamed');
          return saved.ok() ? ((await saved.json()) as { charts: { backdrop?: string }[] }) : null;
        })
        .toMatchObject({ charts: [{ backdrop: 'dots' }] });
    },
  );

  await demoStep(
    page,
    '1859',
    'Two charts side by side: the new one keeps Settings › Appearance’s background (Topo lines)',
    async () => {
      await page.getByRole('button', { name: /^Chart grid: / }).click();
      await page.getByRole('menuitemradio', { name: 'Two charts side by side' }).click();
      await expect(chart(1).getByTestId('chart-backdrop')).toHaveAttribute('data-backdrop', 'dots');
      await expect(chart(2).getByTestId('chart-backdrop')).toHaveAttribute('data-backdrop', 'topo');
      await page.getByRole('button', { name: /^Chart grid: / }).click();
      await page.getByRole('menuitemradio', { name: 'One chart' }).click();
    },
  );

  await demoStep(
    page,
    '1860',
    'Camera › With the background: the PNG has the dots under the bars, as on the screen',
    async () => {
      const match = await snapshotOverBackground(page);
      expect(match.markPixels).toBeGreaterThan(2000);
      expect(match.same).toBeGreaterThan(0.99);
      expect(match.marks).toBeGreaterThan(0.95);
    },
  );

  await demoStep(
    page,
    '1861',
    'Two charts, Bar replay from 02/01/2024: both watermarks read REPLAY and the date they stand at',
    async () => {
      await page.getByRole('button', { name: /^Chart grid: / }).click();
      await page.getByRole('menuitemradio', { name: 'Two charts side by side' }).click();
      await chart(1)
        .getByTestId('chart-canvas')
        .click({ position: { x: 300, y: 200 } });
      await page.getByRole('button', { name: 'Replay', exact: true }).click();
      const bar = page.getByRole('toolbar', { name: 'Bar replay' });
      await bar.getByRole('button', { name: /^Start date/ }).click();
      const calendar = page.getByRole('dialog', { name: 'Start date' });
      await calendar.getByRole('combobox', { name: 'Year' }).selectOption('2024');
      await calendar.getByRole('combobox', { name: 'Month' }).selectOption('Jan');
      await calendar.getByRole('button', { name: '02/01/2024' }).click();
      await expect(bar.getByText('02/01/2024', { exact: true }).first()).toBeVisible();
    },
  );
});

/** Settings › Appearance, opened from the top bar; `act` there, then the dialog is closed. */
async function appearance(
  page: Page,
  act: (dialog: ReturnType<Page['getByRole']>) => Promise<void>,
) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Appearance' }).click();
  await act(dialog);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
}

test('a background behind Today and Markets, and Terminal mode on Amber terminal (ER6)', async ({
  page,
}) => {
  await freshStart(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await backdrop(page, 'dots', 'reduced');
  await page.goto('/#/markets');
  const breadth = page.getByRole('region', { name: 'Breadth' });
  await expect(breadth.getByRole('table', { name: 'Breadth by market' })).toBeVisible();

  await demoStep(
    page,
    '1889',
    'Settings › Appearance › Behind Today and Markets too: the dots show between Markets’ cards, never in them',
    async () => {
      // The page's left margin beside Sectors, and the inside of the Breadth card.
      const markets = await page.getByRole('region', { name: 'Markets' }).boundingBox();
      const sectors = await page.getByRole('region', { name: 'Sectors' }).boundingBox();
      const card = await breadth.boundingBox();
      if (markets === null || sectors === null || card === null) throw new Error('no layout');
      const margin = {
        x: markets.x + 1,
        y: sectors.y,
        width: sectors.x - markets.x - 2,
        height: 300,
      };
      const inside = {
        x: card.x + 8,
        y: card.y + 8,
        width: card.width - 16,
        height: card.height - 16,
      };
      const shots = () =>
        Promise.all(
          [margin, inside].map((clip) => page.screenshot({ clip, animations: 'disabled' })),
        );
      const [marginOff, insideOff] = await shots();
      await appearance(page, async (dialog) => {
        await dialog.getByRole('checkbox', { name: 'Behind Today and Markets too' }).check();
      });
      await expect(page.getByTestId('page-backdrop')).toHaveAttribute('data-backdrop', 'dots');
      const [marginOn, insideOn] = await shots();
      expect(marginOn?.equals(marginOff ?? Buffer.alloc(0))).toBe(false);
      expect(insideOn?.equals(insideOff ?? Buffer.alloc(0))).toBe(true);
    },
  );

  await demoStep(
    page,
    '1890',
    'Ghost history: it stays behind the chart, Settings says so, and Markets has no background',
    async () => {
      await appearance(page, async (dialog) => {
        await dialog
          .getByRole('group', { name: 'Chart background' })
          .getByRole('radio', { name: 'Ghost history' })
          .check();
        await expect(dialog.getByText('This one is drawn behind the chart only.')).toBeVisible();
      });
      await expect(page.getByTestId('page-backdrop')).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '1891',
    'Amber terminal › Terminal mode: the numbers in a monospace font, the candles amber, rising ones hollow',
    async () => {
      await appearance(page, async (dialog) => {
        await dialog
          .getByRole('group', { name: 'Theme' })
          .locator('label', { hasText: 'Amber terminal' })
          .click();
        await dialog.getByRole('checkbox', { name: 'Terminal mode' }).check();
      });
      await page
        .getByRole('navigation', { name: 'Views' })
        .getByRole('button', { name: 'Chart' })
        .click();
      await expect(page.locator('html')).toHaveAttribute('data-terminal', '');
      expect(
        await page.evaluate(() =>
          getComputedStyle(document.documentElement).getPropertyValue('--font-numbers'),
        ),
      ).toContain('monospace');
      await expect.poll(() => amberOnly(page)).toBe(true);
    },
  );

  await demoStep(
    page,
    '1892',
    'Dark again: Terminal mode rests, the candles are green and red, the numbers in the text’s font',
    async () => {
      await appearance(page, async (dialog) => {
        await dialog
          .getByRole('group', { name: 'Theme' })
          .locator('label', { hasText: /^AaDark$/ })
          .click();
        await expect(dialog.getByRole('checkbox', { name: 'Terminal mode' })).toHaveCount(0);
      });
      await expect(page.locator('html')).not.toHaveAttribute('data-terminal');
      await expect.poll(async () => (await chartInk(page, [green, dim]))[0]).toBeGreaterThan(200);
      expect((await chartInk(page, [dim]))[0]).toBe(0);
    },
  );
});

test('the menus: a column for the tick; Terminal mode follows Windows (ER7)', async ({ page }) => {
  await freshStart(page);
  await page.setViewportSize({ width: 1440, height: 800 }); // the camera is in the bar from 1440 px
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();

  await demoStep(
    page,
    '1903',
    'Camera menu: With the background has its place for the tick, empty while off, ticked when on',
    async () => {
      await page.getByRole('button', { name: 'Take a snapshot' }).click();
      const option = page.getByRole('menuitemcheckbox', { name: 'With the background' });
      const download = page.getByRole('menuitem', { name: 'Download PNG' });
      const tick = option.locator(':scope > span[aria-hidden="true"] svg');
      const labelLeft = async (name: string) =>
        (await page.getByRole('menu').getByText(name, { exact: true }).boundingBox())?.x;
      // The labels line up: the action keeps the same empty column as the toggle.
      expect(await labelLeft('With the background')).toBe(await labelLeft('Download PNG'));
      // The column widens the menu, which still ends inside the window by the camera (within a
      // pixel: the toolbar lays out at fractions, and CI's fonts end the button 0.375 px further).
      const box = await page.getByRole('menu', { name: 'Snapshot' }).boundingBox();
      expect((box?.x ?? Infinity) + (box?.width ?? 0)).toBeLessThanOrEqual(1441);
      await expect(download.locator(':scope > span[aria-hidden="true"]')).toBeEmpty();
      await expect(option).not.toBeChecked();
      await expect(tick).toHaveCount(0);
      await option.click(); // the menu stays open for the picture
      await expect(option).toBeChecked();
      await expect(tick).toHaveCount(1);
      await option.click();
      await expect(tick).toHaveCount(0);
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '1904',
    'Follow Windows, At night Amber terminal with Terminal mode: on while the system is dark, off by day',
    async () => {
      const html = page.locator('html');
      await page.emulateMedia({ colorScheme: 'light' });
      await appearance(page, async (dialog) => {
        await dialog.getByLabel('At night').selectOption('amber');
        await dialog.getByRole('checkbox', { name: 'Follow Windows' }).check();
        await dialog.getByRole('checkbox', { name: 'Terminal mode' }).check();
      });
      await expect(html).not.toHaveAttribute('data-terminal');
      await page.emulateMedia({ colorScheme: 'dark' });
      await expect(html).toHaveAttribute('data-theme', 'amber');
      await expect(html).toHaveAttribute('data-terminal', '');
      await expect.poll(() => amberOnly(page)).toBe(true);
      await page.emulateMedia({ colorScheme: 'light' });
      await expect(html).not.toHaveAttribute('data-terminal');
      await expect.poll(async () => (await chartInk(page, [green, dim]))[0]).toBeGreaterThan(200);
      expect((await chartInk(page, [dim]))[0]).toBe(0);
    },
  );
});
