import { expect, test, type Page } from '@playwright/test';

import { freshStart, openTab } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * Picking several rows (WV3, ADR 0263) means the same in the four lists: Ctrl+click adds a row,
 * the checkboxes show, the bar under the list acts on them, and no row moves. The watchlist's own
 * steps are the demo's (demo-wv.spec.ts 2118 to 2121).
 */

const bar = (page: Page) => page.getByRole('toolbar', { name: 'Selected symbols' });

test('the holdings, the movers and a screen’s result pick rows as the watchlist does', async ({
  page,
}) => {
  await freshStart(page);
  await seedLedger(page);

  // The holdings: one with no bars has nothing to chart, so it cannot be picked.
  await openTab(page, 'Portfolio');
  const holdings = page.getByRole('table', { name: 'Holdings' });
  await expect(holdings.getByRole('checkbox')).toHaveCount(2);
  const last = holdings.getByRole('row', { name: /TEVA\.TA/ });
  const before = await last.boundingBox();
  await holdings.getByRole('row', { name: /AAPL/ }).click({ modifiers: ['Control'] });
  await last.click({ modifiers: ['Control'] });
  await expect(bar(page).getByRole('status')).toHaveText('2 selected');
  expect(await last.boundingBox()).toEqual(before);

  // Compared on the chart: the picked one that is not the chart's symbol.
  await bar(page).getByRole('button', { name: 'Compare' }).click();
  await expect(page).toHaveURL(/#\/?(chart)?$/);
  await expect(
    page.getByRole('list', { name: 'Compared symbols' }).getByRole('listitem'),
  ).toHaveCount(1);

  // The movers: a checkbox of its own, and a plain click still charts the row.
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  const movers = page.getByRole('region', { name: 'Movers' });
  await movers.getByRole('checkbox', { name: 'Select NVDA' }).click();
  await expect(bar(page).getByRole('status')).toHaveText('1 selected');
  await movers.getByRole('radio', { name: 'Down' }).or(movers.getByText('Down')).first().click();
  await expect(bar(page)).toHaveCount(0); // another list starts with nothing picked

  // A screen's result.
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await openTab(page, 'Screener');
  const screener = page.getByRole('region', { name: 'Screener' });
  await screener.getByRole('button', { name: 'Run screen' }).click();
  const result = screener.getByRole('table', { name: 'Screen results' });
  await result
    .getByRole('rowheader')
    .first()
    .click({ modifiers: ['Control'] });
  await expect(bar(page).getByRole('status')).toHaveText('1 selected');
  await page.getByRole('button', { name: 'Clear the selection' }).click();
  await expect(bar(page)).toHaveCount(0);
});
