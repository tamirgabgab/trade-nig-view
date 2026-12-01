import { expect, test } from '@playwright/test';

import { dailyRows, freshStart } from './fixtures.ts';

// The e2e universe has two sectors (XLK over AAPL, NVDA and MSFT; XLF over JPM), a Tel Aviv
// group (TA35 and TEVA.TA, on Tel Aviv's days) and SPY as the market (E2, ADR 0067).

/** "+12.3%" as the heatmap writes a fraction. */
const percent = (x: number) => `${x > 0 ? '+' : ''}${(x * 100).toFixed(1)}%`;

test('the Research view shows returns by sector and a relative strength line', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Research', exact: true }).click();
  const research = page.getByRole('region', { name: 'Research' });
  const table = research.getByRole('table', { name: 'Returns by sector' });

  // One row per sector, read from its ETF; the week's return is from the close 7 days before.
  const xlk = dailyRows('XLK.csv');
  const last = xlk.at(-1);
  const weekAgo = xlk.findLast((r) => r.date <= '2026-11-13');
  if (last === undefined || weekAgo === undefined) throw new Error('XLK fixture too short');
  const tech = table.getByRole('row', { name: /Information Technology/ });
  await expect(tech.getByRole('cell').first()).toContainText(
    percent(last.adjClose / weekAgo.adjClose - 1),
  );
  await expect(table.getByRole('row', { name: /Financials/ })).toBeVisible();
  await expect(table.getByRole('row', { name: /SPY the market/ })).toBeVisible();

  // Opened, a sector lists its members, each against the ETF.
  await expect(table.getByRole('row', { name: /AAPL/ })).toHaveCount(0);
  await tech.getByRole('button', { name: /Information Technology/ }).click();
  for (const symbol of ['AAPL', 'NVDA', 'MSFT']) {
    await expect(table.getByRole('row', { name: new RegExp(symbol) })).toBeVisible();
  }
  // Tel Aviv is its own group, against its index by price.
  await table.getByRole('button', { name: /Tel Aviv 35/ }).click();
  await expect(table.getByRole('row', { name: /TEVA\.TA/ })).toBeVisible();
  await expect(
    research.getByText('Against TA35 both sides are price returns: an index pays no dividends.'),
  ).toBeVisible();

  // Price returns: the three months hold XLK's dividend only in the total return.
  const quarterAgo = xlk.findLast((r) => r.date <= '2026-08-20');
  if (quarterAgo === undefined) throw new Error('XLK fixture too short');
  await expect(tech.getByRole('cell').nth(2)).toContainText(
    percent(last.adjClose / quarterAgo.adjClose - 1),
  );
  await research.getByRole('button', { name: 'Price return' }).click();
  await expect(tech.getByRole('cell').nth(2)).toContainText(
    percent(last.close / quarterAgo.close - 1),
  );

  // The trend of a member opens its relative strength against its sector's ETF.
  await table.getByRole('button', { name: /^Relative strength of AAPL against XLK/ }).click();
  await expect(research.getByRole('tab', { name: 'Relative strength' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(research.getByRole('status')).toContainText('AAPL against XLK since');
  await expect(research.getByRole('img', { name: /^AAPL against XLK, 100 on/ })).toBeVisible();

  // A Tel Aviv share is set against its own index, in shekels. (Against SPY it would be taken
  // to dollars: the e2e backend has no exchange rate, and the view says why it cannot.)
  await research.getByRole('combobox', { name: 'Symbol' }).selectOption('TEVA.TA');
  await expect(research.getByRole('status')).toContainText('TEVA.TA against TA35.TA since');
  await research.getByRole('combobox', { name: 'Against' }).selectOption('SPY');
  await expect(research.getByRole('alert')).toContainText('no exchange rate to the dollar');
  await research.getByRole('combobox', { name: 'Against' }).selectOption('');

  // The learn page opens from the view; a symbol's name charts it.
  await research.getByRole('link', { name: 'Relative strength' }).click();
  await expect(page.getByRole('heading', { name: 'Relative strength' }).first()).toBeVisible();
  await page.keyboard.press('Escape');
  await research.getByRole('tab', { name: 'Returns' }).click();
  await table.getByRole('button', { name: 'XLF', exact: true }).click();
  await expect(research).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^XLF/ }).first()).toBeVisible();
});
