import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// NT5 (ADR 0168): an event study on the e2e data, saved by name and watched. The e2e backend is
// shared: the saved study and the watcher are deleted in `finally`.
test('NT5: Mondays on AAPL, saved, watched, and an occurrence opens the chart', async ({
  page,
}) => {
  test.setTimeout(180_000);
  await freshStart(page);
  let watcher: string | undefined;
  try {
    await page.getByRole('button', { name: 'Sectors', exact: true }).click();
    const research = page.getByRole('region', { name: 'Sectors', exact: true });
    await research.getByRole('tab', { name: 'Events' }).click();
    await research.getByRole('textbox', { name: 'Title' }).fill('E2E Mondays');
    await research.getByRole('textbox', { name: 'Symbols' }).fill('AAPL');
    await research.getByRole('checkbox', { name: 'Mon', exact: true }).check();
    await research.getByRole('button', { name: 'Run the study' }).click();

    const facts = research.getByLabel('The study');
    await expect(facts).toContainText('1 studied of 1', { timeout: 120_000 });
    const table = research.getByRole('table', { name: 'Each horizon' });
    await expect(table.getByRole('row')).toHaveCount(5); // the head and Settings' 1, 5, 10, 21
    await expect(research.getByRole('img', { name: /average net path/ })).toBeVisible();

    // Saved by name, it is listed.
    await research.getByRole('textbox', { name: 'Save as' }).fill('e2e-mondays');
    await research.getByRole('button', { name: 'Save the study' }).click();
    await expect(
      research.getByRole('combobox', { name: 'Saved studies' }).locator('option', {
        hasText: 'e2e-mondays',
      }),
    ).toHaveCount(1);

    // Watch this: a watcher on AAPL with a follow-up at the default horizon.
    await research.getByRole('button', { name: 'Watch this' }).click();
    await expect(page.getByRole('status').filter({ hasText: 'Created watcher' })).toBeVisible();
    const alerts = (await (await page.request.get('/api/alerts')).json()) as {
      alerts: { id: string; title: string; research?: { horizon: number } }[];
    };
    const made = alerts.alerts.find((a) => a.title === 'E2E Mondays');
    watcher = made?.id;
    expect(made?.research).toMatchObject({ horizon: 10 });

    // An occurrence opens the chart at its bar.
    const occurrences = research.getByRole('region', { name: 'Occurrences' });
    await occurrences.getByRole('row').nth(1).click();
    await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  } finally {
    if (watcher !== undefined) await page.request.delete(`/api/alerts/${watcher}`);
    await page.request.delete('/api/research/events/saved/e2e-mondays');
  }
});
