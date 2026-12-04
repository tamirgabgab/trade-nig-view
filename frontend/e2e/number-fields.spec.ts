import { expect, test, type Locator, type Page } from '@playwright/test';

import { clearDrawings, freshStart } from './fixtures.ts';
import { measure } from './guideWalk.ts';

/**
 * UX1: every money field shows 10,000,000 whole, grouped, without scrolling, at 1280 and 1440
 * px. Each field visible on a screen gets the value; once left, its grouped layer (what is shown)
 * must read "10,000,000" and fit: scrollWidth <= clientWidth, and no title (a value too wide for
 * its field gets the whole value as its title).
 */
const TYPED = '10000000';
const SHOWN = '10,000,000';

/** Types the value into every visible money field of `scope`; returns how many it checked. */
async function checkMoneyFields(scope: Locator, where: string): Promise<number> {
  const fields = scope.locator('[data-kind="money"]:visible');
  const count = await fields.count();
  for (let i = 0; i < count; i++) {
    const field = fields.nth(i);
    const input = field.locator('input');
    const name = (await input.getAttribute('aria-label')) ?? `#${String(i)}`;
    if (await input.isDisabled()) continue;
    await input.fill(TYPED);
    await input.blur();
    const layer = field.locator('[aria-hidden="true"]').first();
    await expect(layer, `${where} › ${name}`).toHaveText(SHOWN);
    // The text is right-aligned: what does not fit overflows on the left, which scrollWidth does
    // not count on the layer itself; the text's own width is measured instead.
    const fit = await layer.evaluate((el) => ({
      scroll: el.firstElementChild?.scrollWidth ?? Infinity,
      client: el.clientWidth,
    }));
    expect(fit.scroll, `${where} › ${name}: ${JSON.stringify(fit)}`).toBeLessThanOrEqual(
      fit.client,
    );
    await expect(input, `${where} › ${name}`).not.toHaveAttribute('title');
    // Nor does the field cover the next column of a table.
    const cell = await field.evaluate((el) => {
      const td = el.closest('td');
      return td === null
        ? null
        : { field: el.getBoundingClientRect().right, cell: td.getBoundingClientRect().right };
    });
    if (cell !== null) {
      expect(cell.field, `${where} › ${name} inside its cell`).toBeLessThanOrEqual(cell.cell + 0.5);
    }
  }
  return count;
}

async function sidebarTab(page: Page, title: string): Promise<Locator> {
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  await rail.getByRole('button', { name: `Show ${title}`, exact: true }).click();
  return page.getByRole('complementary', { name: 'Watchlist and details' });
}

for (const width of [1280, 1440]) {
  test(`every money field shows 10,000,000 whole at ${String(width)} px`, async ({ page }) => {
    test.setTimeout(120_000);
    await page.setViewportSize({ width, height: 900 });
    await clearDrawings(page);
    await freshStart(page);
    let checked = 0;

    // The chart's side panel: Risk's Position, the backtest's Capital and a fixed-money size.
    checked += await checkMoneyFields(await sidebarTab(page, 'risk'), 'Risk');
    const strategy = await sidebarTab(page, 'strategy');
    await strategy
      .getByRole('combobox', { name: 'Strategy' })
      .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
    await strategy
      .getByRole('combobox', { name: 'Position size' })
      .selectOption({ label: 'Fixed money' });
    checked += await checkMoneyFields(strategy, 'Strategy');

    // A trade plan drawn on the chart opens its tab, with the account it sizes.
    await measure(page, 'Trade plan', [
      [0.4, 0.4],
      [0.5, 0.25],
      [0.5, 0.5],
    ]);
    checked += await checkMoneyFields(
      page.getByRole('complementary', { name: 'Watchlist and details' }),
      'Trade plan',
    );

    // The Planner, tab by tab (the savings vehicles' ceilings shown).
    await page.getByRole('button', { name: 'Planner', exact: true }).click();
    const planner = page.getByRole('region', { name: 'Planner' });
    for (const tab of ['Market', 'Apartment', 'Compare', 'Withdraw']) {
      await planner.getByRole('tab', { name: tab, exact: true }).click();
      if (tab === 'Market') {
        await planner.getByLabel('Compare with a study fund and a provident fund').check();
      }
      checked += await checkMoneyFields(planner, `Planner › ${tab}`);
    }

    // Agents: the board's Capital and a new paper agent's.
    await page.getByRole('button', { name: 'Agents', exact: true }).click();
    const agents = page.getByRole('region', { name: 'Agents' });
    await expect(agents.getByRole('spinbutton', { name: 'Capital' })).toBeVisible();
    checked += await checkMoneyFields(agents, 'Recommendations');
    await agents.getByRole('tab', { name: 'Paper agents' }).click();
    await agents.getByRole('button', { name: 'New paper agent' }).click();
    checked += await checkMoneyFields(
      agents.getByRole('complementary', { name: 'New paper agent' }),
      'New paper agent',
    );

    // An account's and a portfolio's amount (the panels open without a saved model).
    await agents.getByRole('tab', { name: 'Accounts' }).click();
    const accounts = agents.getByRole('tabpanel', { name: 'Accounts' });
    await accounts.getByRole('button', { name: 'Start an account' }).click();
    checked += await checkMoneyFields(
      agents.getByRole('complementary', { name: /^Start the / }),
      'Start an account',
    );
    await page.keyboard.press('Escape');
    await accounts.getByRole('button', { name: /^Portfolio / }).click();
    await accounts.getByRole('button', { name: 'Start a portfolio' }).click();
    checked += await checkMoneyFields(
      agents.getByRole('complementary', { name: 'Start a portfolio' }),
      'Start a portfolio',
    );

    expect(checked).toBeGreaterThanOrEqual(25);
  });
}
