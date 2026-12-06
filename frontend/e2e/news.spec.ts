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
  const burst = list.getByRole('region', { name: '15/10/2026' });
  await expect(burst).toContainText('Unusual');
  await expect(burst.getByRole('link')).toHaveCount(9);
  await page.screenshot({ path: 'test-results/news.png' });
});

// DT8 (ADR 0128): the move from yesterday's close beside each headline, and a stock's next
// earnings date, kept in app.db across a reload; the Trade plan then says whether a plan holds it.
test('DT8: each headline has its day’s move; the earnings date is kept', async ({ page }) => {
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show news' })
    .click();
  const list = page.getByRole('region', { name: 'Headlines by bar' });
  const burst = list.getByRole('region', { name: '15/10/2026' });
  await expect(burst.getByRole('listitem').first()).toContainText('from yesterday’s close');

  const form = page.getByRole('form', { name: 'Next earnings' });
  const date = form.getByRole('textbox', { name: 'Next earnings' });
  await date.fill('29/01/2027');
  await date.press('Tab');
  await form.getByRole('combobox', { name: 'When' }).selectOption('after_close');
  await form.getByRole('button', { name: 'Save date' }).click();
  await expect(form.getByRole('button', { name: 'Clear date' })).toBeVisible();

  await page.reload(); // the News tab stays open
  const again = page.getByRole('form', { name: 'Next earnings' });
  await expect(again.getByRole('textbox', { name: 'Next earnings' })).toHaveValue('29/01/2027');
  await expect(again.getByRole('combobox', { name: 'When' })).toHaveValue('after_close');
  await again.getByRole('button', { name: 'Clear date' }).click();
  await expect(again.getByRole('button', { name: 'Clear date' })).toHaveCount(0);
});
