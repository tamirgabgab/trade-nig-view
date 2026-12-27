import { expect, test, type Page } from '@playwright/test';

import { formatRoute, PAGE_TABS, VIEW_NAME } from '../src/routes.ts';
import type { View } from '../src/store/uiStore.ts';
import { removeModel, saveEdgeModel } from './agentModel.ts';
import { drawnDesk, eachStep } from './deskScan.ts';
import { clearDrawings, clearLedger, freshStart, openTab, reload } from './fixtures.ts';
import { seedEmployer, seedLedger } from './ledgerSeed.ts';

/**
 * Hide amounts (QW5, ADR 0254) cannot leak: with a known ledger, plans that ran and an account that
 * trades, every place is read as it is and again hidden, and no amount may be left in a text, a
 * title, a name or the window's title. A market's price may stay, and the law's own numbers.
 */

/** The page's requests not answered yet: a place is read once its numbers are in. */
const waiting = new WeakMap<Page, Set<unknown>>();

// The ledger's day is Israel's; from its midnight to UTC's the browser of the CI was a day behind.
test.use({ timezoneId: 'Asia/Jerusalem' });

test.beforeEach(async ({ page }) => {
  const open = new Set<unknown>();
  waiting.set(page, open);
  page.on('request', (r) => {
    if (r.resourceType() === 'fetch') open.add(r);
  });
  page.on('requestfinished', (r) => open.delete(r));
  page.on('requestfailed', (r) => open.delete(r));
  // A page left takes its requests with it, and says nothing of them.
  page.on('domcontentloaded', () => {
    open.clear();
  });
  await freshStart(page);
});
test.afterEach(async ({ page }) => {
  await clearLedger(page); // the e2e backend is shared by every spec
  await page.request.delete('/api/symbol-notes/AAPL');
});

/** Every amount with a currency, and every count of units or shares, that the page shows. */
const amounts = (page: Page) =>
  page.evaluate(() => {
    const AMOUNT =
      /[−-]?(?:₪|\$|€|ILS |USD )\s?\d[\d,.]*[KMB]?|\d[\d,.]*[KMB]?\s?(?:₪|\$|€|ILS\b|USD\b)|\d[\d,.]*\s(?:units|shares)\b/g;
    const said = [document.title];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT, (at) =>
      (at as Element).matches('script, style') || !(at as Element).checkVisibility()
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
    );
    for (let at = walker.nextNode(); at !== null; at = walker.nextNode()) {
      const el = at as Element;
      for (const name of ['title', 'aria-label', 'aria-valuetext', 'aria-description', 'alt'])
        said.push(el.getAttribute(name) ?? '');
      // A cell's or a line's whole text, so an amount split over elements is one.
      if (el.matches('td, th, p, li, dd, dt, span, button, text, title, option, label, h1, h2, h3'))
        said.push(el.textContent);
    }
    return [...new Set(said.flatMap((s) => s.match(AMOUNT) ?? []))];
  });

/** The fields that hold an amount, and whether what is typed in them can be read. */
const readable = (page: Page) =>
  page
    .locator('input[data-amount]:visible')
    .evaluateAll((all) =>
      all.filter((e) => getComputedStyle(e).color !== 'rgba(0, 0, 0, 0)').map((e) => e.outerHTML),
    );

/** Nobody's: the law's own numbers (the US estate tax's and the ESPP's thresholds), and the
 *  dollar's rate. */
const PUBLIC = /^\$(?:60|25),000$|^₪1$|^\d\.\d{3} (?:ILS|₪)$/;

const toggle = (page: Page) => page.keyboard.press('Alt+Shift+M');

/** Reads the place both ways. As it is, it must have `least` amounts: a scan that finds nothing
 *  to hide proves nothing. */
async function bothWays(page: Page, place: string, least: number, prices: RegExp | null = null) {
  await expect(page.locator('[data-chunk]')).toHaveCount(0);
  await page.waitForTimeout(300);
  await expect.poll(() => waiting.get(page)?.size, { timeout: 30_000 }).toBe(0);
  await expect
    .configure({ soft: true })
    .poll(async () => (await amounts(page)).length, { message: `${place}: what it shows` })
    .toBeGreaterThanOrEqual(least);
  await toggle(page);
  await expect(page.locator(':root')).toHaveAttribute('data-amounts-hidden');
  // Soft: one run names every place that leaks.
  await expect
    .configure({ soft: true, timeout: 4000 })
    .poll(
      async () => (await amounts(page)).filter((a) => !PUBLIC.test(a) && prices?.test(a) !== true),
      { message: `${place}: still said while hidden` },
    )
    .toEqual([]);
  expect.soft(await readable(page), `${place}: a field still reads`).toEqual([]);
  await toggle(page);
  await expect(page.locator(':root')).not.toHaveAttribute('data-amounts-hidden');
}

/** A place by its address, so none depends on the way in. */
async function go(page: Page, view: View, tab: string | null) {
  await page.goto(formatRoute({ view, tab, profile: null }));
  const region = page.getByRole('region', { name: VIEW_NAME[view], exact: true });
  await region.waitFor();
  return region;
}

test('no amount is left in the Portfolio, Today and the pages of the market', async ({ page }) => {
  test.setTimeout(120_000);
  await seedLedger(page);
  await seedEmployer(page);
  // What a unit of the seeded ledger's symbols costs, now and in its transactions: it stays.
  const holdings = (await (await page.request.get('/api/ledger/overview')).json()) as {
    holdings: { price: number | null }[];
  };
  const quotes = holdings.holdings.flatMap((h) => (h.price === null ? [] : [h.price]));
  const list = [...quotes, 60, 100, 120, 130].map((p) => p.toFixed(2).replace('.', '\\.'));
  const market = new RegExp(`^(?:[₪$](?:${list.join('|')})|(?:${list.join('|')}) USD)$`);

  const portfolio = await go(page, 'portfolio', null);
  await portfolio.getByRole('table', { name: 'Holdings' }).waitFor();
  const tabs = await portfolio.getByRole('tablist').first().getByRole('tab').allTextContents();
  expect(tabs.length).toBeGreaterThan(7);
  for (const tab of tabs) {
    await portfolio.getByRole('tab', { name: tab, exact: true }).click();
    // The headline has six on every tab; each tab has its own beside them.
    await bothWays(page, `Portfolio › ${tab}`, 8, market);
  }
  await portfolio.getByRole('tab', { name: 'Holdings', exact: true }).click();
  await portfolio.getByRole('radio', { name: 'Map' }).check();
  await bothWays(page, 'Portfolio › Holdings › Map', 8, market);

  // WV8: a holding's value taken apart: the units and the value, not the close and the rate.
  await portfolio.getByRole('radio', { name: 'Table' }).check();
  const row = portfolio.getByRole('row', { name: /AAPL Select/ });
  await row
    .locator('[data-explained]')
    .filter({ hasText: '₪' })
    .last()
    .click({ modifiers: ['Alt'] });
  const box = page.getByRole('dialog', { name: /^Where / });
  await box.locator('[data-result]').waitFor();
  await bothWays(page, 'Where a number comes from', 8, market);
  await page.keyboard.press('Escape');

  await go(page, 'today', null);
  await expect(page.getByRole('button', { name: /moved it most/ })).toBeVisible();
  await bothWays(page, 'Today', 2);
  // WV6: the day of the seeded sale: the day's amount, its causes and the sale.
  const day = await go(page, 'day', '2026-01-07');
  await day.getByRole('group', { name: 'What you did · 1' }).waitFor();
  await day.getByRole('table', { name: 'What moved it' }).waitFor();
  await bothWays(page, 'Day', 5, market);
  // WV7: a symbol held, by its holding and its transactions.
  const symbol = await go(page, 'symbol', 'AAPL');
  await symbol.getByRole('table', { name: 'What you hold' }).waitFor();
  // Its three transactions, and any decision a spec before this one wrote on it.
  await symbol.getByRole('group', { name: /^What you did · \d+$/ }).waitFor();
  await bothWays(page, 'Symbol', 8, market);
  for (const view of ['markets', 'research', 'screener', 'calendar', 'board', 'wall'] as const) {
    await go(page, view, null);
    await bothWays(page, VIEW_NAME[view], 0);
  }
});

test('no amount is left in the Planner, with every plan run', async ({ page }) => {
  test.setTimeout(180_000);
  await go(page, 'planner', 'market');
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  for (const [tab, name] of PAGE_TABS.planner) {
    await go(page, 'planner', tab);
    if (tab === 'hindsight') {
      await planner.getByLabel('Tickers to add').fill('aapl');
      await planner.getByLabel('Tickers to add').press('Enter');
    }
    for (const run of ['Run', 'Compare', 'Run history']) {
      const button = planner.getByRole('button', { name: run, exact: true });
      if ((await button.count()) > 0) await button.click();
    }
    // The differences from a baseline and an open year (UI1).
    if (tab === 'market' || tab === 'home') {
      // A tab left stays mounted: only this one's.
      const panel = planner.getByRole('tabpanel', { name, exact: true });
      await panel.getByRole('button', { name: 'Keep as baseline' }).click();
      const field = panel.getByLabel(tab === 'home' ? 'Price ₪' : 'Deposit fee %');
      await field.fill(tab === 'home' ? '2100000' : '1');
      await field.press('Control+Enter');
      await panel.getByText(/difference from the baseline/).waitFor();
      await panel
        .getByRole('button', { name: /^20\d\d$/ })
        .first()
        .click();
    }
    if (tab === 'equity') {
      for (const stock of ['ESPP stock', 'RSU stock']) {
        const field = planner.getByRole('combobox', { name: stock });
        await field.fill('AAPL');
        await field.press('Enter');
        await planner.getByRole('button', { name: `Clear ${stock}` }).waitFor();
      }
      await planner.getByLabel('Gross salary ₪ a month').fill('25000');
      await expect(planner.getByText(/income tax ₪/)).toBeVisible();
      // A field shows what it holds while it is typed in.
      await planner.getByLabel('Gross salary ₪ a month').blur();
    }
    await bothWays(page, `Planner › ${name}`, name === 'Track' ? 0 : 5, /^\$\d+\.\d\d$/);
  }
});

test('no amount is left in the Agents, with a model’s board and an account', async ({ page }) => {
  test.setTimeout(300_000);
  let name: string | null = null;
  try {
    name = await saveEdgeModel(page.request);
    const agents = await go(page, 'agents', 'recommendations');
    await agents
      .getByRole('radiogroup', { name: 'Profile' })
      .getByRole('radio', { name: 'Long-term' })
      .click();
    await agents.getByRole('article').waitFor({ timeout: 60_000 });
    await bothWays(page, 'Agents › Recommendations', 1);
    await go(page, 'agents', 'accounts');
    const accounts = agents.getByRole('tabpanel', { name: 'Accounts' });
    await accounts.getByRole('button', { name: /^Long-term/ }).click();
    await accounts.getByRole('button', { name: 'Start an account' }).click();
    await bothWays(page, 'Agents › Start an account', 1);
    await agents.getByLabel('I have seen this').check();
    await agents.getByRole('button', { name: 'Start the account' }).click();
    await agents.getByRole('region', { name: 'Long-term account' }).waitFor();
    await bothWays(page, 'Agents › Accounts', 1);
    for (const [tab, title] of PAGE_TABS.agents.slice(1)) {
      await go(page, 'agents', tab);
      await bothWays(page, `Agents › ${title}`, 0);
    }
  } finally {
    await removeModel(page.request, name);
  }
});

test('no amount is left in a backtest’s results and the Desk’s plan', async ({ page }) => {
  test.setTimeout(180_000);
  await openTab(page, 'Strategy');
  const strategy = page.getByRole('region', { name: 'Strategy' });
  await strategy
    .getByRole('combobox', { name: 'Strategy' })
    .selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
  await strategy.getByRole('button', { name: 'Run backtest' }).click();
  await expect(strategy.getByText(/Done: its numbers are in the results/)).toBeVisible({
    timeout: 30_000,
  });
  const results = page.getByRole('region', { name: 'Results panel' });
  for (const tab of await results.getByRole('tab').allTextContents()) {
    await results.getByRole('tab', { name: tab, exact: true }).click();
    await bothWays(page, `Results › ${tab}`, 0);
  }
  await eachStep(await drawnDesk(page), (title) => bothWays(page, `Desk › ${title}`, 0));
  await clearDrawings(page);
});

test('no amount is left in what the user wrote: a symbol’s note and a thesis (QW7)', async ({
  page,
}) => {
  const said = 'Sell when my 12 shares are worth $50,000';
  await seedLedger(page);
  await page.request.put('/api/symbol-notes/AAPL', { data: { note: said } });
  await page.request.post('/api/ledger/theses/AAPL', { data: { why: said, sell_when: said } });
  await page.goto('/');
  // The chart's legend, the watchlist's badge and the symbol's card.
  await expect(page.getByTestId('symbol-note')).toContainText('$50,000');
  await expect(page.getByRole('img', { name: `Note: ${said}` })).toBeVisible();
  await bothWays(page, 'Chart', 2);
  await go(page, 'portfolio', 'holdings');
  await page.getByRole('button', { name: 'Add transaction' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add transaction' });
  await dialog.getByRole('combobox', { name: 'Kind' }).selectOption('sell');
  await dialog.getByRole('textbox', { name: 'Symbol' }).fill('AAPL');
  await expect(dialog.getByText(/would make you sell AAPL/)).toBeVisible();
  await toggle(page);
  await expect(dialog.getByText(/would make you sell AAPL/)).not.toContainText(/\d/);
});

test('hidden stays hidden: over a reload, in a dialog and in a field, until it is turned off', async ({
  page,
}) => {
  await seedLedger(page);
  await page.goto('/');
  await openTab(page, 'Portfolio');
  const table = page.getByRole('table', { name: 'Holdings' });
  const total = table.getByRole('row', { name: /^Total/ });
  await expect(total).toContainText(/₪\d/);
  await toggle(page);
  await expect(total).not.toContainText(/₪\d/);
  await expect(table).toContainText('••••');
  await expect(table).toContainText('%');
  const mark = page.getByRole('button', { name: 'Hide amounts', exact: true });
  await expect(mark).toContainText('Amounts hidden');
  await reload(page);
  await expect(mark).toHaveAttribute('aria-pressed', 'true');
  await expect(table).toContainText('••••');

  // A field's amount shows only while it is being typed in.
  await page.getByRole('button', { name: 'Add transaction' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add transaction' });
  const units = dialog.getByRole('spinbutton', { name: 'Units', exact: true });
  await units.fill('12345');
  await expect(units).not.toHaveCSS('color', 'rgba(0, 0, 0, 0)');
  await dialog.getByRole('textbox', { name: 'Note' }).focus();
  await expect(units).toHaveCSS('color', 'rgba(0, 0, 0, 0)');
  await toggle(page);
  await expect(units).not.toHaveCSS('color', 'rgba(0, 0, 0, 0)');
});

test('the map: the arrows go between the squares, and hidden they keep the percents', async ({
  page,
}) => {
  await seedLedger(page);
  await page.goto('/');
  await openTab(page, 'Portfolio');
  await page.getByRole('radio', { name: 'Map' }).check();
  const map = page.getByRole('group', { name: /^Holdings by value/ });
  const squares = map.getByRole('button');
  await expect(squares).toHaveCount(3);
  // One Tab stop; an arrow moves it.
  await expect(map.locator('button[tabindex="0"]')).toHaveCount(1);
  await map.locator('button[tabindex="0"]').focus();
  const been = new Set<string | null | undefined>();
  for (const key of ['Up', 'Right', 'Down', 'Left', 'Up']) {
    await page.keyboard.press(`Arrow${key}`);
    been.add(await page.evaluate(() => document.activeElement?.getAttribute('data-square')));
  }
  expect(been.size).toBeGreaterThan(1);
  expect(been).not.toContain(null);
  await toggle(page);
  const teva = map.getByRole('button', { name: /^TEVA/ });
  await expect(teva).toHaveAttribute('title', /••••, [\d.]+% of the portfolio/);
  await expect(teva).not.toHaveAttribute('title', /₪/);
});
