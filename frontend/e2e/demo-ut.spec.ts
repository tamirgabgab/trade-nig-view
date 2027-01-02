import { expect, test, type Locator, type Page } from '@playwright/test';

import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { freshStart, openTab } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';
import { stubLessons } from './lessonsStub.ts';

/**
 * Phase UT's demo on the E2E data at 1280×800, in the order of the screens (HANDOFF.md, UT9's
 * track). A step's number is shown only when the video shows all that the step names; the checks
 * assert what a test can. Not here: 1480 (What fired needs an alert that fired, which the offline
 * E2E backend never has; Today is shown under 1393 and 1400) and 1484 (Data quality and News have
 * no warning on the E2E data). `scripts/demo-videos UT` records it.
 */

test.afterEach(saveDemo);

const rail = (page: Page) => page.getByRole('toolbar', { name: 'Sidebar widgets' });
const views = (page: Page) => page.getByRole('navigation', { name: 'Views' });
/** The page never scrolls sideways. */
const overflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

async function box(locator: Locator) {
  const found = await locator.boundingBox();
  if (found === null) throw new Error(`not on screen: ${locator.toString()}`);
  return found;
}

async function theme(page: Page, name: 'Light' | 'Dark'): Promise<void> {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Appearance' }).click();
  await dialog.locator('label', { hasText: name }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', name.toLowerCase());
  await page.keyboard.press('Escape');
}

/** The Planner's Withdraw tab run over history on AAPL: a sentence, warnings and Assumptions. */
async function withdrawHistory(page: Page): Promise<Locator> {
  await views(page).getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
  await withdraw.getByLabel('Starts on', { exact: true }).blur();
  await withdraw.getByLabel('Amount ₪ a month, net').fill('6000');
  await withdraw.getByRole('button', { name: 'Run history' }).click();
  await expect(withdraw.getByText(/^Assumptions \(\d+\)$/)).toBeVisible({ timeout: 30_000 });
  return withdraw;
}

/** A backtest of the example strategy, its results panel open. */
async function backtest(page: Page): Promise<Locator> {
  await openTab(page, 'Strategy');
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await expect(panel.getByRole('img').first()).toHaveAccessibleName(/strategy ended at/, {
    timeout: 30_000,
  });
  return panel;
}

test('Phase UT in the order of the screens, dark', async ({ page }) => {
  test.setTimeout(RECORDING ? 900_000 : 180_000);
  await page.setViewportSize({ width: 1280, height: 800 });
  await stubLessons(page);
  await freshStart(page);
  await seedLedger(page);

  await demoStep(
    page,
    '1476',
    'The bell: Clear all asks first and says Today forgets them too',
    async () => {
      await page.request.post('/api/inbox', {
        data: { title: 'Could not save the layout', link: { view: 'markets' } },
      });
      const bell = page.getByRole('button', { name: /^Notifications/ });
      await expect(bell).toHaveAccessibleName('Notifications, 1 unread', { timeout: 15_000 });
      await bell.click();
      const notes = page.getByRole('dialog', { name: 'Notifications' });
      await expect(notes.getByRole('listitem')).toHaveCount(1);
      await notes.getByRole('button', { name: 'Clear all' }).click();
      const ask = page.getByRole('alertdialog');
      await expect(ask).toContainText('Today no longer lists the alerts among them');
      await ask.getByRole('button', { name: 'Clear notifications' }).click();
      await expect(bell).toHaveAccessibleName('Notifications');
    },
  );

  await demoStep(
    page,
    '1477',
    'The rail: the pins, More tabs with no tooltip over it, Show names, the right click',
    async () => {
      for (const name of ['Show alerts', 'Show strategy', 'Open today']) {
        await expect(rail(page).getByRole('button', { name })).toBeVisible();
      }
      const more = rail(page).getByRole('button', { name: 'More tabs' });
      await more.hover();
      await more.click();
      await expect(page.getByRole('menu', { name: 'More tabs' })).toBeVisible();
      await expect(page.getByRole('tooltip')).toHaveCount(0);
      await page.keyboard.press('Escape');
      await rail(page).getByRole('button', { name: 'Show names' }).click();
      await expect(rail(page)).toHaveAttribute('data-names', '');
      await rail(page).getByRole('button', { name: 'Show news' }).click({ button: 'right' });
      await expect(page.getByRole('menu', { name: 'Rail buttons' })).toBeVisible();
      await page.keyboard.press('Escape');
      await rail(page).getByRole('button', { name: 'Hide names' }).click();
      await expect(rail(page)).not.toHaveAttribute('data-names', '');
    },
  );

  await demoStep(
    page,
    '1478',
    'The side panel: Strategy at half the window, Widen, the watchlist below, the legend wraps',
    async () => {
      await openTab(page, 'Strategy');
      const panel = page.locator('#side-panel');
      expect((await box(panel)).width).toBeCloseTo(640, -1);
      const narrow = page.getByRole('button', { name: 'Narrow the panel' });
      await expect(narrow).toHaveAttribute('aria-pressed', 'true');
      await narrow.click();
      await page.getByRole('button', { name: 'Widen the panel' }).click();
      await expect(narrow).toBeVisible();
      await page.getByRole('button', { name: 'Open below' }).click();
      await page.getByRole('menuitemcheckbox', { name: 'Watchlist' }).click();
      await expect(page.locator('#sidebar-below-title')).toHaveText('Watchlist');
      // The legend wraps to a second line before the price axis instead of running under it.
      const legend = page.getByLabel('Price legend');
      const open = await box(legend.locator('[data-field="O"]'));
      const close = await box(legend.locator('[data-field="C"]'));
      // The price axis: the right-most canvas as tall as the chart.
      const chart = await box(page.getByTestId('chart-canvas'));
      const axisX = Math.max(
        ...(await page
          .getByTestId('chart-canvas')
          .locator('canvas')
          .evaluateAll(
            (all, h) =>
              all
                .map((c) => c.getBoundingClientRect())
                .filter((r) => r.height > h)
                .map((r) => r.left),
            chart.height / 2,
          )),
      );
      expect(close.y).toBeGreaterThan(open.y);
      expect(close.x + close.width).toBeLessThanOrEqual(axisX);
      expect(await overflow(page)).toBe(0);
      await page.getByRole('button', { name: 'Close Watchlist' }).click();
      await openTab(page, 'Watchlist');
    },
  );

  await demoStep(
    page,
    '1479',
    'The navigator in a replay: drag the box, Shift+→ moves one bar, the window stays',
    async () => {
      const slider = page.getByRole('slider', { name: 'Visible bars' });
      await page.getByRole('button', { name: 'Replay', exact: true }).click();
      const bar = page.getByRole('toolbar', { name: 'Bar replay' });
      await bar.getByRole('button', { name: /^Start date/ }).click();
      const calendar = page.getByRole('dialog', { name: 'Start date' });
      await calendar.getByRole('combobox', { name: 'Year' }).selectOption('2024');
      await calendar.getByRole('combobox', { name: 'Month' }).selectOption('Jan');
      await calendar.getByRole('button', { name: '02/01/2024' }).click();
      await expect(slider).toHaveAttribute('aria-valuetext', / to 02\/01\/2024$/);
      const b = await box(slider);
      await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
      await page.mouse.down();
      await page.mouse.move(b.x + b.width / 2 - 150, b.y + b.height / 2, { steps: 5 });
      await page.mouse.up();
      // Its right end: the left one can move by up to a bar with a step (docs/FLAKES.md).
      const end = async () => (await slider.getAttribute('aria-valuetext'))?.split(' to ')[1];
      const dragged = await end();
      expect(dragged).not.toBe('02/01/2024');
      await page.keyboard.press('Shift+ArrowRight');
      // The replay is a bar further on; the window the box shows has not moved.
      await expect(page.getByRole('button', { name: 'Scroll to the latest bar' })).toBeVisible();
      expect(await end()).toBe(dragged);
      await page.getByRole('button', { name: 'Scroll to the latest bar' }).click();
      await expect(slider).toHaveAttribute('aria-valuetext', / to 03\/01\/2024$/);
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '1393',
    'Today: first of the Pages, before Calendar; #/today; Ctrl+K › Open today',
    async () => {
      const buttons = await rail(page)
        .getByRole('button')
        .evaluateAll((all) => all.map((b) => b.getAttribute('aria-label') ?? ''));
      // Portfolio stands between them since DP1.
      const at = buttons.indexOf('Open today');
      expect(buttons.slice(at, at + 3)).toEqual(['Open today', 'Open portfolio', 'Open calendar']);
      await rail(page).getByRole('button', { name: 'Open today' }).click();
      await expect(page).toHaveURL(/#\/today$/);
      await views(page).getByRole('button', { name: 'Chart', exact: true }).click();
      await page.getByTestId('chart-canvas').click();
      await page.keyboard.press('Control+k');
      await page.keyboard.type('Open today');
      await page.keyboard.press('Enter');
      await expect(page).toHaveURL(/#\/today$/);
    },
  );

  await demoStep(
    page,
    '1400',
    'Mark all as seen: Since moves, the new rows go, after F5 and in a second window',
    async () => {
      const today = page.getByRole('region', { name: 'Today' });
      const since = today.getByText(/^Since/);
      const before = await since.textContent();
      const portfolio = today.getByRole('group', { name: /^Portfolio · / });
      await expect(portfolio.getByRole('button', { name: /Added buy AAPL/ }).first()).toBeVisible();
      await today.getByRole('button', { name: 'Mark all as seen' }).click();
      await expect(portfolio.getByRole('button', { name: /Added / })).toHaveCount(0);
      await expect(since).not.toHaveText(before ?? '');
      await page.reload();
      await expect(
        page.getByRole('group', { name: /^Portfolio · / }).getByRole('button', { name: /Added / }),
      ).toHaveCount(0);
      const other = await page.context().newPage();
      await other.goto('/#/today');
      await expect(other.getByRole('region', { name: 'Today' }).getByText(/^Since/)).toBeVisible();
      await expect(
        other.getByRole('group', { name: /^Portfolio · / }).getByRole('button', { name: /Added / }),
      ).toHaveCount(0);
      await other.close();
    },
  );

  await demoStep(
    page,
    '1481',
    'One kit on the page charts: Israel over time, Portfolio › Performance, the Equity, Research',
    async () => {
      await views(page).getByRole('button', { name: 'Markets', exact: true }).click();
      const israel = page.getByRole('region', { name: 'Israel over time' });
      await expect(
        israel.getByRole('button', { name: 'Download PNG: Bank of Israel rate' }),
      ).toBeVisible();
      await views(page).getByRole('button', { name: 'Chart', exact: true }).click();
      await openTab(page, 'Portfolio');
      const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
      await portfolio.getByRole('tab', { name: 'Performance' }).click();
      await expect(
        portfolio.getByRole('button', { name: /^Download PNG: / }).first(),
      ).toBeVisible();
      await views(page).getByRole('button', { name: 'Chart', exact: true }).click();
      const results = await backtest(page);
      await expect(results.getByRole('button', { name: /^Download PNG: / }).first()).toBeVisible();
      await views(page).getByRole('button', { name: 'Sectors', exact: true }).click();
      const research = page.getByRole('region', { name: 'Sectors', exact: true });
      await research.getByRole('tab', { name: 'Correlation' }).click();
      await research
        .getByRole('table', { name: 'Correlation of daily returns' })
        .getByRole('button', { name: /^SPY and XLK:/ })
        .click();
      await expect(research.getByRole('button', { name: /^Download PNG: / }).first()).toBeVisible();
    },
  );

  await demoStep(
    page,
    '1482',
    'The Planner: the sentence, the warnings, Assumptions and the chart before the cards',
    async () => {
      const withdraw = await withdrawHistory(page);
      const fold = withdraw.getByText(/^Assumptions \(\d+\)$/);
      const chart = withdraw.getByRole('img').first();
      const cards = withdraw.locator('dl').first();
      const [f, c, d] = await Promise.all([box(fold), box(chart), box(cards)]);
      expect(f.y).toBeLessThan(c.y);
      expect(c.y).toBeLessThan(d.y);
    },
  );

  await demoStep(
    page,
    '1483',
    "UT1's polish: a KPI on one line, the equity axis whole, Lessons, EmptyState",
    async () => {
      const withdraw = page.getByRole('tabpanel', { name: 'Withdraw' });
      const tall = await withdraw
        .locator('dl > div > dd:first-of-type')
        .evaluateAll((values) =>
          values
            .filter(
              (dd) =>
                dd.getBoundingClientRect().height > 1.8 * parseFloat(getComputedStyle(dd).fontSize),
            )
            .map((dd) => dd.textContent),
        );
      expect(tall).toEqual([]);
      await views(page).getByRole('button', { name: 'Chart', exact: true }).click();
      const results = page.getByRole('region', { name: 'Results panel' }); // 1481's backtest
      const equity = results.getByRole('img', { name: /^Equity from/ });
      const clipped = await equity.evaluate((svg) => {
        const left = svg.getBoundingClientRect().left;
        return [...svg.querySelectorAll('text')].filter(
          (t) => t.getBoundingClientRect().left < left - 0.5,
        ).length;
      });
      expect(clipped).toBe(0);
      await rail(page).getByRole('button', { name: 'Show trade plan' }).click();
      await page.getByRole('tab', { name: 'Journal' }).click();
      const emotion = page
        .getByRole('region', { name: 'Lessons' })
        .getByRole('table', { name: 'Emotion tags' });
      await emotion.scrollIntoViewIfNeeded();
      await expect(emotion.getByRole('row', { name: /^FOMO/ })).toBeVisible();
      // Each row two lines at most: the name and numbers, the interval under the rate.
      const tallRows = await emotion
        .locator('tbody tr')
        .evaluateAll(
          (rows) =>
            rows.filter(
              (row) =>
                row.getBoundingClientRect().height >
                3.2 * parseFloat(getComputedStyle(row).fontSize),
            ).length,
        );
      expect(tallRows).toBe(0);
      // BT's walkthrough computes it on the same server.
      await page.route('**/api/ranking', (route) =>
        route.fulfill({ json: { result: null, stale: false, job: null } }),
      );
      await views(page).getByRole('button', { name: 'Agents', exact: true }).click();
      await page.getByRole('tab', { name: 'Ranking' }).click();
      await expect(page.getByText(/^Not computed yet/)).toBeVisible();
      await expect(page.getByRole('button', { name: 'Recompute', exact: true })).toBeVisible();
    },
  );
});

test('a window 960 wide, dark and light', async ({ page }) => {
  await page.setViewportSize({ width: 960, height: 720 });
  await freshStart(page);
  await demoStep(
    page,
    '1485',
    'At 960: no Show names, the panel floats over the chart, no sideways scroll',
    async () => {
      for (const name of ['Dark', 'Light'] as const) {
        await theme(page, name);
        await views(page).getByRole('button', { name: 'Chart', exact: true }).click();
        await expect(rail(page).getByRole('button', { name: 'Show names' })).toHaveCount(0);
        await openTab(page, 'Watchlist');
        const panel = await box(page.locator('#side-panel'));
        const chart = await box(page.getByTestId('chart-canvas'));
        // Floating: the panel lies over the chart instead of beside it.
        expect(panel.x).toBeLessThan(chart.x + chart.width - 100);
        await page.keyboard.press('Escape');
        for (const view of ['Markets', 'Sectors', 'Planner', 'Agents']) {
          await views(page).getByRole('button', { name: view, exact: true }).click();
          await expect(
            page.getByRole('heading', { level: 1, name: view, exact: true }),
          ).toBeVisible();
          expect(await overflow(page)).toBe(0);
        }
      }
    },
  );
});
