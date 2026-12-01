import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';

// E9 (ADR 0080). The e2e backend is offline, so its cache is seeded with AAPL's synthetic
// headlines (e2e/data/seed_news.py): one a weekday, and bursts of nine on three unusual days.
test('E9: the News tab opens on the event study, then the headlines by bar; marks switch on', async ({
  page,
}) => {
  await freshStart(page);
  const legend = page.getByLabel('Price legend');
  await expect(legend.locator('[data-field="C"]')).toBeVisible();

  const marks = legend.getByRole('button', { name: 'News marks' });
  await expect(marks).toHaveAttribute('aria-pressed', 'false');
  await marks.click();
  await expect(marks).toHaveAttribute('aria-pressed', 'true');

  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show news' })
    .click();
  const card = page.getByRole('region', { name: 'Headline', exact: true });
  await expect(card).toContainText('AAPL after unusual news');
  await expect(card).toContainText('3 of 3 unusual days');
  await page.getByText('Details', { exact: true }).click();
  await expect(
    page.getByRole('table', { name: 'Excess return by day' }).getByRole('row'),
  ).toHaveCount(18); // the header, -5 to +10, and the other days

  const list = page.getByRole('region', { name: 'Headlines by bar' });
  const later = list.getByRole('region', { name: 'After the last close' });
  await expect(later.getByRole('link', { name: 'After the close' })).toHaveAttribute(
    'target',
    '_blank',
  );
  const burst = list.getByRole('region', { name: 'Thu 15 Oct 2026' });
  await expect(burst).toContainText('Unusual');
  await expect(burst.getByRole('link')).toHaveCount(9);
  await page.screenshot({ path: 'test-results/news.png' });
});
