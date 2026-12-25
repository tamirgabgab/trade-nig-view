/**
 * UT1, the polish of what exists: nothing cut, clipped or covered at 1280×800 (the window the
 * review found the defects in). Each check names the defect it guards.
 */
import { expect, test, type Locator, type Page } from '@playwright/test';

import { freshStart, openTab } from './fixtures.ts';
import { stubLessons } from './lessonsStub.ts';

/** The texts under `root` that their box cuts: an ellipsis, a hidden overflow, or a button whose
 *  label is wider than the button. A tooltip inside a control is not its text and is skipped. */
async function cut(root: Locator): Promise<string[]> {
  return root.evaluate((element) => {
    const found: string[] = [];
    for (const el of element.querySelectorAll<HTMLElement>('*')) {
      const unseen = 'svg, [role="tooltip"], .visually-hidden'; // the last: a screen reader's
      if (!el.checkVisibility() || el.closest(unseen) !== null) continue;
      if (el.querySelector('[role="tooltip"]') !== null) continue;
      const style = getComputedStyle(el);
      const clips =
        el.tagName === 'BUTTON' ||
        style.textOverflow === 'ellipsis' ||
        style.overflowX === 'hidden' ||
        style.overflowX === 'clip';
      const text = el.textContent.trim();
      if (clips && text !== '' && el.scrollWidth > el.clientWidth + 1)
        found.push(text.slice(0, 80));
    }
    return found;
  });
}

/** The tick labels of an SVG chart that stick out of its left edge. */
async function clippedTicks(chart: Locator): Promise<string[]> {
  return chart.evaluate((svg) => {
    const left = svg.getBoundingClientRect().left;
    return [...svg.querySelectorAll('text')]
      .filter((t) => t.getBoundingClientRect().left < left - 0.5)
      .map((t) => t.textContent);
  });
}

async function backtest(page: Page): Promise<{ tab: Locator; panel: Locator }> {
  await page.getByRole('button', { name: 'Show strategy' }).click();
  const tab = page.getByRole('region', { name: 'Strategy' });
  await tab
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await tab.getByRole('button', { name: 'Run backtest' }).click();
  const panel = page.getByRole('region', { name: 'Results panel' });
  await expect(panel.getByRole('img').first()).toHaveAccessibleName(/strategy ended at/, {
    timeout: 30_000,
  });
  return { tab, panel };
}

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('UT1: the rail scrolls inside its height and leaves the bottom bar uncovered', async ({
  page,
}) => {
  const link = page.getByRole('link', { name: 'Charts by TradingView' });
  const box = await link.boundingBox();
  expect(box).not.toBeNull();
  if (box === null) return;
  // The link's right end is the topmost element at its own point, not a rail button.
  const top = await page.evaluate(
    ([x, y]) => document.elementFromPoint(x, y)?.closest('a')?.textContent ?? null,
    [box.x + box.width - 4, box.y + box.height / 2] as const,
  );
  expect(top).toContain('Charts by TradingView');
  // Every rail button still reachable: the last one scrolls into view above the bottom bar.
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  const last = rail.getByRole('button').last();
  await last.scrollIntoViewIfNeeded();
  const lastBox = await last.boundingBox();
  expect(lastBox !== null && lastBox.y + lastBox.height <= box.y).toBe(true);
});

test('UT1: the Strategy panel and its results cut no text, the equity axis clips no label', async ({
  page,
}) => {
  const { tab, panel } = await backtest(page);
  expect(await wrapped(panel)).toEqual([]);
  // The sections stay in one row, the active one in view.
  const sections = tab.getByRole('navigation', { name: 'Strategy sections' }).getByRole('button');
  const tops = await sections.evaluateAll((buttons) =>
    buttons.map((b) => b.getBoundingClientRect().top),
  );
  expect(new Set(tops).size).toBe(1);
  // Every section unfolded: the last anchor scrolled into view when it is current.
  for (const name of ['Evaluate', 'Leaderboard', 'Ideas']) {
    await sections.filter({ hasText: name }).click();
  }
  await expect(sections.last()).toHaveAttribute('aria-current', 'location');
  // Each anchor marks its own section, not the one above it (UI1).
  for (const name of ['Build', 'Backtest', 'Evaluate', 'Leaderboard', 'Ideas']) {
    const anchor = sections.filter({ hasText: name });
    await anchor.click();
    await expect(anchor).toHaveAttribute('aria-current', 'location');
    await page.waitForTimeout(150); // past the scroll the click started
    await expect(anchor).toHaveAttribute('aria-current', 'location');
  }
  const inRow = await sections.last().evaluate((anchor) => {
    const a = anchor.getBoundingClientRect();
    const row = anchor.parentElement?.getBoundingClientRect();
    return row !== undefined && a.left >= row.left - 0.5 && a.right <= row.right + 0.5;
  });
  expect(inRow).toBe(true);
  expect(await cut(tab)).toEqual([]);
  expect(await cut(panel)).toEqual([]);
  const equity = panel.getByRole('img', { name: /^Equity from/ });
  expect(await clippedTicks(equity)).toEqual([]);
});

/** The key numbers under `root` that take more than one line (UT1: a value stays on one line). */
async function wrapped(root: Locator): Promise<string[]> {
  return root.locator('dl > div > dd:first-of-type').evaluateAll((values) =>
    values
      .filter((dd) => {
        const size = parseFloat(getComputedStyle(dd).fontSize);
        return (
          dd.scrollWidth > dd.clientWidth + 1 || dd.getBoundingClientRect().height > 1.8 * size
        );
      })
      .map((dd) => dd.textContent),
  );
}

test('UT1: a Planner card’s value on one line, what it counts on its own line', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Planner', exact: true }).click();
  const planner = page.getByRole('region', { name: 'Planner' });
  await planner.getByRole('tab', { name: 'Market' }).click();
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await planner.getByRole('tab', { name: 'Withdraw' }).click();
  const withdraw = planner.getByRole('tabpanel', { name: 'Withdraw' });
  await withdraw.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
  await withdraw.getByLabel('Starts on', { exact: true }).blur();
  await withdraw.getByLabel('Amount ₪ a month, net').fill('6000');
  await withdraw.getByRole('button', { name: 'Run history' }).click();
  const lasts = withdraw.locator('dl').getByText('Lasts in', { exact: true }).locator('..');
  await expect(lasts).toContainText('of the 179 starts');
  expect(await wrapped(withdraw)).toEqual([]);
});

test('UT1: the lessons table keeps each row to two lines, its names pinned while it scrolls', async ({
  page,
}) => {
  await stubLessons(page);
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show trade plan' })
    .click();
  await page.getByRole('tab', { name: 'Journal' }).click();
  const emotion = page
    .getByRole('region', { name: 'Lessons' })
    .getByRole('table', { name: 'Emotion tags' });
  await expect(emotion.getByRole('row', { name: /^FOMO/ })).toContainText('worse (q 0.020)');
  await emotion.scrollIntoViewIfNeeded();
  await page.screenshot({ path: 'test-results/ut1-lessons.png' });
  // A body row: the name and the numbers on one line, the interval under the rate (two at most).
  const tall = await emotion.locator('tbody tr').evaluateAll((rows) =>
    rows
      .filter((row) => {
        const size = parseFloat(getComputedStyle(row).fontSize);
        return row.getBoundingClientRect().height > 3.2 * size;
      })
      .map((row) => row.textContent),
  );
  expect(tall).toEqual([]);
  // The tag's name stays in view while the numbers scroll sideways.
  const frame = emotion.locator('..');
  await frame.evaluate((box) => {
    box.scrollLeft = box.scrollWidth;
  });
  const name = emotion.getByRole('rowheader').first();
  const [nameBox, frameBox] = await Promise.all([name.boundingBox(), frame.boundingBox()]);
  expect(nameBox !== null && frameBox !== null && nameBox.x >= frameBox.x - 0.5).toBe(true);
});

test('UT1: the Settings list shows a shadow at its bottom edge while more sections are below', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const list = page
    .getByRole('dialog', { name: 'Settings' })
    .getByRole('tablist', { name: 'Settings sections' });
  const box = list.locator('..');
  // At 1280×800 the sections are taller than the list: more below, then none at the end.
  expect(await list.evaluate((l) => l.scrollHeight > l.clientHeight)).toBe(true);
  await expect(box).toHaveAttribute('data-more', '');
  await list.evaluate((l) => {
    l.scrollTop = l.scrollHeight;
  });
  await expect(box).not.toHaveAttribute('data-more');
});

test('UT1: the symbol card follows the watchlist with no gap on a tall window', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  const heatmap = page.getByRole('region', { name: "Day's change heatmap" });
  const card = page.getByRole('region', { name: 'Symbol details' });
  const [above, below] = await Promise.all([heatmap.boundingBox(), card.boundingBox()]);
  expect(above !== null && below !== null && below.y - (above.y + above.height) < 40).toBe(true);
});

test('UT1: at 960 no view is wider than the window, the header wraps its actions', async ({
  page,
}) => {
  await page.setViewportSize({ width: 960, height: 720 });
  const views = page.getByRole('navigation', { name: 'Views' });
  for (const name of ['Markets', 'Sectors', 'Planner', 'Agents']) {
    await views.getByRole('button', { name, exact: true }).click();
    await expect(page.getByRole('heading', { level: 1, name, exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      960,
    );
  }
  await views.getByRole('button', { name: 'Chart', exact: true }).click(); // the rail is the chart's
  await openTab(page, 'Screener');
  await expect(page.getByRole('heading', { level: 1, name: 'Screener' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(960);
});
