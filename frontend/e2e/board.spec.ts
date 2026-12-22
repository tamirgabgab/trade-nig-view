import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { WATCHER } from './guideWalk.ts';

// NT6 (ADR 0169). A watcher's save wakes the alerts' check, which writes its board row on the
// offline E2E bars; the board's event stream shows it, then its pause and mute.

test('NT6: the Watch board shows a watcher’s row live; it pauses, mutes and opens the chart', async ({
  page,
}) => {
  await freshStart(page);
  await page.keyboard.press('Alt+Shift+8');
  const board = page.getByRole('region', { name: 'Watch board', exact: true });
  await expect(board.getByText(/No active watchers/)).toBeVisible();

  const made = (await (await page.request.post('/api/alerts', { data: WATCHER })).json()) as {
    id: string;
  };
  try {
    const rows = board.getByRole('region', { name: 'Watch board rows' });
    const row = rows.getByRole('row').filter({ hasText: 'AAPL' });
    await expect(row).toContainText('Above SMA 20');
    await expect(row).toContainText(/[01] of 1/);
    // LK8: what blocks it and how far it is, or that the rule holds.
    await expect(row).toContainText(/Price > SMA 20.*σ.*ATR|None: the rule holds/);
    await page.screenshot({ path: 'test-results/watch-board.png' });

    // Its conditions: the value, the threshold and the distance of each.
    await row.getByRole('button', { name: /^(Met|Not met)/ }).click();
    const conditions = board.getByRole('table', { name: 'Conditions' });
    await expect(conditions).toContainText('Price > SMA 20');
    await expect(conditions).toContainText('σ');

    await board.getByRole('combobox', { name: 'Filter by state' }).selectOption('paused');
    await expect(board.getByText('No row matches these filters.')).toBeVisible();
    await board.getByRole('button', { name: 'Clear filters' }).click();

    await row.getByRole('button', { name: 'Pause AAPL' }).click();
    await expect(row).toContainText('Paused');
    await row.getByRole('button', { name: 'Resume AAPL' }).click();
    await expect(row).not.toContainText('Paused');
    await row.getByRole('button', { name: 'Mute AAPL on Telegram' }).click();
    await expect(row).toContainText('Muted');
    await expect(row.getByRole('button', { name: 'Unmute AAPL on Telegram' })).toBeVisible();

    await row.getByRole('button', { name: 'AAPL', exact: true }).click();
    await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D');
    await expect(page.getByRole('list', { name: 'Indicators on the chart' })).toContainText(
      'SMA 20',
    );
  } finally {
    // The e2e backend is shared: the specs after this one see no watcher.
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});
