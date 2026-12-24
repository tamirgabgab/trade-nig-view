import { expect, test } from '@playwright/test';

import { freshStart, openTab } from './fixtures.ts';

// The e2e backend is offline (fixtures only): nothing downloads, and the Backfill section still
// shows what the cache holds of each symbol (E1, ADR 0066).
test('the Data quality tab lists every symbol in the Backfill and corporate-actions tables', async ({
  page,
}) => {
  await freshStart(page);
  // The table is read when it opens: the chart's bars are in the cache first (the navigator comes with them).
  await expect(page.getByRole('slider', { name: 'Visible bars' })).toBeVisible();
  await openTab(page, 'Data quality');

  const backfill = page.getByRole('region', { name: 'Backfill', exact: true });
  await expect(backfill.getByRole('status')).toHaveText(
    'OFFLINE=1 serves fixtures only: nothing is downloaded.',
  );
  // Offline there is nothing to start.
  await expect(backfill.getByRole('button', { name: 'Start backfill' })).toHaveCount(0);

  // The chart's symbol and the watchlist's quotes have loaded their daily fixtures: each row
  // shows the year its daily bars start, and no intraday series can be backfilled offline.
  const table = backfill.getByRole('table', { name: 'Backfill by symbol' });
  const aapl = table.getByRole('row', { name: /AAPL/ });
  await expect(aapl.getByRole('cell').first()).toHaveText(/^(19|20)\d\d$/);
  await expect(aapl.getByRole('checkbox')).toHaveCount(0);

  // A click on a symbol charts it.
  await table.getByRole('button', { name: 'MSFT' }).click();
  await expect(page.getByRole('button', { name: /^MSFT/ }).first()).toBeVisible();

  // Every US stock and ETF is listed for the corporate-actions check; offline none is checked.
  const actions = page.getByRole('region', { name: 'Corporate actions of every symbol' });
  await expect(actions.getByText(/the check needs alpaca and yahoo/)).toBeVisible();
  const rows = actions.getByRole('table', { name: 'Corporate actions by symbol' });
  await expect(rows.getByRole('row', { name: /AAPL/ })).toContainText('not yet');
  await expect(rows.getByRole('row', { name: /SPX/ })).toHaveCount(0);
});
