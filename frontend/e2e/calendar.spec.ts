import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

const legend = (page: Page) => page.getByLabel('Price legend');

// The calendar (LP1, ADR 0150) on the e2e fixtures (e2e/data/calendar/events.json: AAPL's
// dividends and Yahoo's earnings dates, MSFT's dividend, NVDA's split), the NYSE's days off and
// the Bank of Israel's decisions. The page's clock is fixed on 16/11/2026.

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date('2026-11-16T15:00:00Z'));
  await freshStart(page);
});

test('the rail opens the month with today marked, each event with its source', async ({ page }) => {
  await page.getByRole('button', { name: 'Open calendar' }).click();
  await expect(page).toHaveURL(/#\/calendar$/);
  const calendar = page.getByRole('region', { name: 'Calendar' });
  await expect(calendar.getByText('Nov 2026')).toBeVisible();
  await expect(calendar.locator('td[aria-current="date"]')).toContainText('16');

  const grid = calendar.getByRole('table', { name: 'Nov 2026 events' });
  const event = (name: string) => grid.getByRole('button', { name });
  await expect(
    event('AAPL dividend $0.26, pays 13/11/2026 (Alpaca): open on the chart'),
  ).toBeVisible();
  await expect(
    event('MSFT dividend $0.91, pays 10/12/2026 (Alpaca): open on the chart'),
  ).toBeVisible();
  await expect(
    event('Market closed: Thanksgiving (NYSE calendar): open on the chart'),
  ).toBeVisible();
  await expect(event('Early close at 13:00 (NYSE calendar): open on the chart')).toBeVisible();
  await expect(
    event('Bank of Israel rate decision, 16:00 (Bank of Israel): open on the chart'),
  ).toBeVisible();

  // The filters: a kind off hides its events.
  await calendar.getByRole('checkbox', { name: 'Dividends' }).uncheck();
  await expect(grid.getByRole('button', { name: /dividend/ })).toHaveCount(0);
  await calendar.getByRole('checkbox', { name: 'Dividends' }).check();

  // Yahoo's next date, two months on: unofficial and estimated.
  await calendar.getByRole('button', { name: 'Next month' }).click();
  await calendar.getByRole('button', { name: 'Next month' }).click();
  await expect(calendar.getByText('Jan 2027')).toBeVisible();
  await expect(
    calendar.getByRole('button', {
      name: 'AAPL earnings, after the close (Yahoo, unofficial, may move, estimated): open on the chart',
    }),
  ).toBeVisible();

  // The agenda of this month, back from the arrows.
  await calendar.getByRole('button', { name: 'This month' }).click();
  await calendar.getByRole('radio', { name: 'Agenda' }).click();
  const agenda = calendar.getByRole('list', { name: 'Nov 2026 agenda' });
  await expect(agenda.getByRole('heading', { name: '26/11/2026' })).toBeVisible();

  // A click opens the symbol on the chart.
  await agenda
    .getByRole('button', {
      name: 'AAPL dividend $0.26, pays 13/11/2026 (Alpaca): open on the chart',
    })
    .click();
  await expect(page).toHaveURL(/#\/chart$/);
  await page.mouse.move(0, 0);
  await expect(legend(page)).toContainText('Apple Inc.');
});

test('the command palette opens the calendar', async ({ page }) => {
  await page.keyboard.press('Control+k');
  await page.keyboard.type('Open calendar');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('region', { name: 'Calendar' })).toBeVisible();
  await expect(page).toHaveURL(/#\/calendar$/);
});

test('Export .ics downloads the year ahead of the kinds shown (SA1)', async ({ page }) => {
  await page.getByRole('button', { name: 'Open calendar' }).click();
  const calendar = page.getByRole('region', { name: 'Calendar' });
  const link = calendar.getByRole('link', { name: 'Export .ics' });
  await expect(link).toHaveAttribute('href', /start=2026-11-16&end=2027-11-16/);
  const response = await page.request.get(String(await link.getAttribute('href')));
  expect(response.headers()['content-type']).toContain('text/calendar');
  const text = await response.text();
  expect(text.startsWith('BEGIN:VCALENDAR\r\n')).toBe(true);
  expect(text).toContain('SUMMARY:MSFT dividend');
});
