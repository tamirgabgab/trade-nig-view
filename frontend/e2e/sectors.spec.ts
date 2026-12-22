import { expect, test } from '@playwright/test';

import { dailyRows, freshStart, percentText } from './fixtures.ts';

// The e2e universe has two sectors (XLK over AAPL, NVDA and MSFT; XLF over JPM), a Tel Aviv
// group (TA35 and TEVA.TA, on Tel Aviv's days) and SPY as the market (E2, ADR 0067).

/** "+12.34%" as the heatmap writes a fraction. */
const percent = (x: number) => percentText(x);

test('the Sectors view shows returns by sector and a relative strength line', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });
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
  await research.getByRole('radio', { name: 'Price return' }).click();
  await expect(tech.getByRole('cell').nth(2)).toContainText(
    percent(last.close / quarterAgo.close - 1),
  );

  // The trend of a member opens its relative strength against its sector's ETF.
  await table.getByRole('button', { name: /^Relative strength of AAPL against XLK/ }).click();
  await expect(research.getByRole('tab', { name: 'Relative strength' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(research.getByRole('status')).toContainText('AAPL against XLK: ');
  await expect(research.getByRole('img', { name: /^AAPL against XLK, 100 on/ })).toBeVisible();

  // A Tel Aviv share is set against its own index, in shekels. (Against SPY it would be taken
  // to dollars: the e2e backend has no exchange rate, and the view says why it cannot.)
  await research.getByRole('combobox', { name: 'Symbol' }).selectOption('TEVA.TA');
  await expect(research.getByRole('status')).toContainText('TEVA.TA against TA35.TA: ');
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

test('the sector map: one tile per member, coloured by its return, charts a tile (G4)', async ({
  page,
}) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });
  await research.getByRole('tab', { name: 'Map' }).click();
  const map = research.getByRole('group', { name: /^The sectors' members by their/ });
  await expect(map).toHaveAccessibleName("The sectors' members by their 1M total return");
  const tech = map.getByRole('group', { name: 'Information Technology' });
  await expect(tech.getByRole('button')).toHaveCount(3);
  await expect(research.getByRole('note')).toContainText('Survivorship');
  await research.getByRole('combobox', { name: 'Period' }).selectOption('1Y');
  await expect(
    research.getByRole('group', { name: "The sectors' members by their 1Y total return" }),
  ).toBeVisible();
  await tech.getByRole('button', { name: /^NVDA / }).click();
  await expect(research).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^NVDA/ }).first()).toBeVisible();
});

test('correlation, rotation and breadth of the sectors', async ({ page }) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });

  // Correlation: the market and the two sector ETFs, 1 on the diagonal, a number in each cell.
  await research.getByRole('tab', { name: 'Correlation' }).click();
  const matrix = research.getByRole('table', { name: 'Correlation of daily returns' });
  await expect(matrix.getByRole('columnheader')).toHaveText(['SPY', 'XLK', 'XLF']);
  await expect(matrix.getByRole('row').nth(1).getByRole('cell').first()).toHaveText('1.00');
  await expect(research.getByText(/over the last 63 of the 1200 sessions/)).toBeVisible();
  // A cell opens its pair over time.
  await matrix.getByRole('button', { name: /^SPY and XLK:/ }).click();
  await expect(
    research.getByRole('img', { name: /^The correlation of SPY and XLK over 63 sessions/ }),
  ).toBeVisible();
  // Tel Aviv's index can join, with the note on closing times; fewer days are shared.
  await research.getByRole('checkbox', { name: /Add the other markets/ }).check();
  await expect(matrix.getByRole('columnheader')).toHaveText(['SPY', 'XLK', 'XLF', 'TA35']);
  await expect(research.getByText(/Different closing times/)).toBeVisible();
  // A sector's members: the survivorship warning.
  await research.getByRole('combobox', { name: 'Set' }).selectOption('Information Technology');
  await expect(matrix.getByRole('columnheader')).toHaveText(['XLK', 'AAPL', 'NVDA', 'MSFT']);
  await expect(research.getByRole('note')).toContainText('leading stocks of 2026');

  // Rotation: the ETFs against SPY by default, each named on the map and in the table.
  await research.getByRole('button', { name: 'see the sectors by their ETFs' }).click();
  await expect(research.getByRole('tab', { name: 'Rotation' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  const map = research.getByRole('img', { name: /^Rotation against SPY/ });
  await expect(map).toBeVisible();
  await expect(map.getByText('XLK', { exact: true })).toBeVisible();
  const rows = research.getByRole('table', { name: 'Rotation by symbol' });
  await expect(rows.getByRole('row', { name: /^XLF/ })).toContainText(
    /Leading|Weakening|Lagging|Improving/,
  );
  await expect(research.getByRole('note')).toHaveCount(0); // ETFs: no survivorship warning
  // G4: the player replays the trail and stops on the last day; under reduced motion each step
  // jumps (no transition on the heads).
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const day = research.getByRole('slider', { name: 'Day of the trail' });
  const last = await day.getAttribute('aria-valuetext');
  await research.getByRole('button', { name: 'Play' }).click();
  await expect(research.getByRole('button', { name: 'Pause' })).toBeVisible();
  const glide = await research
    .locator('[data-symbol="XLK"] > g')
    .evaluate((el) => getComputedStyle(el).transitionDuration);
  expect(glide).toBe('0s');
  await expect(research.getByRole('button', { name: 'Play' })).toBeVisible({ timeout: 15_000 });
  await expect(day).toHaveAttribute('aria-valuetext', last ?? '');
  await page.emulateMedia({ reducedMotion: null });
  // A name in the table follows its symbol.
  await rows.getByRole('button', { name: /XLF/ }).click();
  await expect(rows.getByRole('button', { name: /XLF/ })).toHaveAttribute('aria-pressed', 'true');
  await research.getByRole('combobox', { name: 'Set' }).selectOption('Tel Aviv 35');
  await expect(research.getByRole('img', { name: /^Rotation against TA35/ })).toBeVisible();
  await expect(research.getByText(/\(price returns: an index\)/)).toBeVisible();
  // LK5: a watchlist against SPY, its quadrants the same in each symbol's own moves.
  const set = research.getByRole('combobox', { name: 'Set' });
  await set.selectOption({ label: 'Default' });
  await expect(research.getByRole('img', { name: /^Rotation against SPY/ })).toBeVisible();
  const apple = rows.getByRole('row', { name: /^AAPL/ });
  await expect(rows.getByRole('row', { name: /^SPY/ })).toHaveCount(0);
  const [strength, quadrant] = [apple.getByRole('cell').nth(0), apple.getByRole('cell').nth(2)];
  const [plain, where] = [await strength.textContent(), await quadrant.textContent()];
  await research.getByRole('checkbox', { name: "In each symbol's own moves" }).check();
  await expect(strength).not.toHaveText(plain ?? '');
  await expect(quadrant).toHaveText(where ?? '');

  // Breadth: every US stock, the warning always, both shares and the advance/decline line.
  await research.getByRole('tab', { name: 'Breadth' }).click();
  await expect(research.getByRole('note')).toContainText('Survivorship');
  await expect(research.getByText(/^4 members on 20\/11\/2026:/)).toBeVisible();
  await expect(research.getByRole('img', { name: /^Percent of members above/ })).toBeVisible();
  await expect(research.getByRole('img', { name: /^Advance\/decline line from/ })).toBeVisible();
  await research.getByRole('radio', { name: '3Y' }).click();
  await expect(
    research.getByRole('img', { name: /^Advance\/decline line from \d{2}\/11\/2023/ }),
  ).toBeVisible();
  // The learn page says why.
  await research.getByRole('link', { name: 'Market breadth' }).first().click();
  await expect(page.getByRole('heading', { name: 'Market breadth' }).first()).toBeVisible();
});

test('the ETF lab: SPY against its sector ETFs net of costs, and every setting (QB2b)', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await freshStart(page);
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });
  await research.getByRole('tab', { name: 'ETF lab' }).click();
  const table = research.getByRole('table', { name: 'SPY against the portfolios of its members' });
  await expect(table).toBeVisible({ timeout: 30_000 });
  // Paper only, always; no survivorship on the sector ETFs (they do not drop out, QB9's review);
  // 1/N is the benchmark and each other method says, in words, whether it beats it.
  await expect(research.getByText('Paper only:')).toBeVisible();
  await expect(research.getByText('Survivorship:')).toHaveCount(0);
  await expect(table.getByRole('row', { name: /^1\/N/ })).toContainText('The benchmark');
  await expect(table.getByRole('row', { name: /^Long-only, capped/ })).toContainText(
    /(Does not beat|Beats) 1\/N/,
  );
  await expect(research.getByRole('status')).toContainText('1/N');
  await expect(
    research.getByRole('table', { name: "SPY's style weights and the returns they imply" }),
  ).toBeVisible();
  // Every setting: in the background, then kept with its trials.
  await research.getByRole('button', { name: 'Run every setting' }).click();
  const grid = research.getByRole('table', { name: "Every setting's walk" });
  await expect(grid).toBeVisible({ timeout: 90_000 });
  await expect(research.getByText(/trials so far/)).toBeVisible();
  // A sector against its stocks.
  await research.getByRole('combobox', { name: 'Set' }).selectOption('Information Technology');
  await expect(
    research.getByRole('table', { name: 'XLK against the portfolios of its members' }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(research.getByText('Not run yet for this set.')).toBeVisible();
});

test('the research universe: its members by sector and nothing loaded before Load (QB4)', async ({
  page,
}) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });
  await research.getByRole('tab', { name: 'Universe' }).click();

  // e2e/data/research: AAPL, NVDA, MSFT and JPM today, GONE in the past (2016 to mid-2019).
  const facts = research.getByRole('definition');
  await expect(facts.first()).toHaveText('5: 4 today, 1 past');
  await expect(research.getByRole('button', { name: 'Load', exact: true })).toBeEnabled();
  await expect(research.getByText(/Nothing loads before Load: 5 members/)).toBeVisible();
  const sectors = research.getByRole('table', { name: "Today's members by sector" });
  await expect(sectors.getByRole('row', { name: /Information Technology/ })).toContainText('3');
  await expect(sectors.getByRole('row', { name: /Past members, or no sector/ })).toContainText('1');
});

test('the relationships lab: Recompute, the tree, the clusters and the breaks (QB5)', async ({
  page,
}) => {
  await freshStart(page);
  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const research = page.getByRole('region', { name: 'Sectors', exact: true });
  await research.getByRole('tab', { name: 'Relations' }).click();
  const recompute = research.getByRole('button', { name: 'Recompute', exact: true });
  await recompute.click();
  await expect(recompute).toBeEnabled({ timeout: 120_000 });

  // The e2e research universe on its last day: AAPL, NVDA, MSFT and JPM, each against its ETF.
  await expect(research.getByLabel('The run')).toContainText('4; 4 members of the S&P 500');
  await expect(
    research.getByRole('img', { name: /minimum spanning tree of 4 stocks/ }),
  ).toBeVisible();
  const breaks = research.getByRole('region', { name: 'Correlation breaks' });
  await expect(breaks.getByRole('row')).toHaveCount(5); // the header and four stocks
  await expect(breaks.getByRole('row', { name: /JPM/ })).toContainText('XLF');

  // A cluster maps its own stocks (here one each: unrelated synthetic returns); a stock shows its rolling correlation and factor exposure
  // (the e2e data has no factor ETFs: the card says which are missing).
  await research.getByRole('button', { name: 'Cluster 1', exact: true }).click();
  await expect(research.getByText('Fewer than two of its stocks are in the matrix.')).toBeVisible();
  await breaks.getByRole('row', { name: /JPM/ }).click();
  await expect(research.getByRole('heading', { name: 'JPM', exact: true })).toBeVisible();
  await expect(
    research.getByRole('img', { name: /JPM's rolling correlation with XLF/ }),
  ).toBeVisible();
  await expect(research.getByRole('region', { name: "JPM's factor exposure" })).toContainText(
    'MTUM',
  );
});
