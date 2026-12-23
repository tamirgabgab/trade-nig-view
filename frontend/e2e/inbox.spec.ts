import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// UT4 (ADR 0189): the notification centre. The e2e backend is offline, so no alert fires here
// (the backend's tests keep the firings, follow-ups, notes and a failed backup); a toast with
// Undo is kept by the page, and a message posted as the page does stands for its failures.
test('UT4: a toast with Undo is kept; a click marks it read and goes where it happened', async ({
  page,
}) => {
  await freshStart(page);
  const bell = page.getByRole('button', { name: /^Notifications/ });
  await expect(bell).toHaveAccessibleName('Notifications');
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await page.keyboard.press('Alt+A');
  const dialog = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  await dialog.getByRole('button', { name: 'Create alert' }).click();
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show alerts' })
    .click();
  await page
    .getByRole('button', { name: /^Delete / })
    .first()
    .click(); // one: no question

  await expect(page.getByRole('status').filter({ hasText: 'Deleted alert' })).toBeVisible();

  await expect(bell).toHaveAccessibleName('Notifications, 1 unread');
  await bell.click();
  const box = page.getByRole('dialog', { name: 'Notifications' });
  const item = box.getByRole('button', { name: /Deleted alert/ });
  await expect(item).toContainText('App');
  await expect(item.getByLabel('Unread')).toBeVisible();

  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  await bell.click();
  await item.click(); // its link is the chart, where the toast was shown
  await expect(box).toBeHidden();
  await expect(page.getByTestId('chart-canvas')).toBeVisible();
  await expect(bell).toHaveAccessibleName('Notifications');
});

test('UT4: two windows agree; Mark all read, the kind filter and Clear all', async ({
  page,
  context,
}) => {
  await freshStart(page);
  for (const title of ['Could not save the layout', 'Could not copy the price']) {
    await page.request.post('/api/inbox', { data: { title, link: { view: 'markets' } } });
  }
  const other = await context.newPage();
  await other.goto('/');
  const mine = page.getByRole('button', { name: /^Notifications/ });
  const theirs = other.getByRole('button', { name: /^Notifications/ });
  for (const bell of [mine, theirs]) {
    await expect(bell).toHaveAccessibleName('Notifications, 2 unread', { timeout: 15_000 });
  }
  // The window's title carries the same number (FL1).
  for (const window of [page, other]) await expect(window).toHaveTitle(/^\(2\) .+ · ChartLab$/);

  await mine.click();
  const box = page.getByRole('dialog', { name: 'Notifications' });
  await expect(box.getByRole('listitem')).toHaveCount(2);
  await box.getByLabel('Show').selectOption('alert');
  await expect(box.getByText('No alert notifications.')).toBeVisible();
  await box.getByLabel('Show').selectOption('all');
  await box.getByRole('button', { name: 'Mark all read' }).click();
  await expect(mine).toHaveAccessibleName('Notifications');
  // The other window reads it at its next poll (10 s).
  await expect(theirs).toHaveAccessibleName('Notifications', { timeout: 15_000 });
  await expect(other).toHaveTitle(/^AAPL .+ · ChartLab$/);

  await box.getByRole('button', { name: 'Clear all' }).click();
  await page.getByRole('alertdialog').getByRole('button', { name: 'Clear notifications' }).click();
  await expect(box).toBeHidden(); // the question's click was outside it
  await mine.click();
  await expect(box.getByText(/^Nothing yet/)).toBeVisible();
  await other.close();
});
