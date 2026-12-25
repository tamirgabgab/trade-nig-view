/**
 * Settings › Agents and Claude (DEF7, ADR 0134): a change is kept in `app.db`, the Agents forms
 * open with it and save to it, the board's capital follows it, the month's Claude spend is shown,
 * and the sections fit a phone at Comfortable and 140% text.
 */
import { expect, test, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

async function section(page: Page, name: string) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name, exact: true }).click();
  return dialog;
}

interface Doc {
  revision: number;
  settings: {
    agents: { account_capital: number; recommendations: number; board_capital: number };
    claude: { why: { model: string; effort: string }; max_tokens: number; budget_usd: number };
  };
}

const saved = async (page: Page) => (await (await page.request.get('/api/settings')).json()) as Doc;

test.beforeEach(async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
});

test.afterEach(async ({ page }) => {
  // The settings document is shared by every spec's browser: back to never saved.
  const doc = await saved(page);
  if (doc.revision > 0) {
    await page.request.delete(`/api/settings?revision=${String(doc.revision)}`);
  }
});

test('Settings › Agents fills a new account and a new board, and their forms save to it', async ({
  page,
}) => {
  test.setTimeout(120_000);
  const agents = await section(page, 'Agents');
  for (const [label, value] of [
    ['Account capital', '50000'],
    ['Recommendations a board', '3'],
    ['Board capital', '20000'],
  ] as const) {
    await agents.getByLabel(label).fill(value);
    await agents.getByLabel(label).press('Enter');
  }
  await page.keyboard.press('Escape');
  await expect
    .poll(async () => (await saved(page)).settings.agents)
    .toMatchObject({ account_capital: 50_000, recommendations: 3, board_capital: 20_000 });

  await page.getByRole('button', { name: 'Agents', exact: true }).click();
  const view = page.getByRole('region', { name: 'Agents' });
  await view.getByRole('tab', { name: 'Recommendations' }).click();
  await expect(view.getByRole('spinbutton', { name: 'Capital' })).toHaveValue('20000');
  await view.getByRole('tab', { name: 'Accounts' }).click();
  const accounts = view.getByRole('tabpanel', { name: 'Accounts' });
  await accounts.getByRole('button', { name: /^Portfolio/ }).click();
  await accounts.getByRole('button', { name: 'Start a portfolio' }).click();
  const start = view.getByRole('complementary', { name: 'Start a portfolio' });
  const amount = start.getByRole('spinbutton', { name: 'Amount ₪' });
  await expect(amount).toHaveValue('50000');
  await amount.fill('70000');
  await amount.press('Enter');
  await start.getByRole('button', { name: 'Save as my default' }).click();
  await expect.poll(async () => (await saved(page)).settings.agents.account_capital).toBe(70_000);
  await start.getByRole('button', { name: 'Reset to app default' }).click();
  await expect(amount).toHaveValue('100000');
  await expect.poll(async () => (await saved(page)).settings.agents.account_capital).toBe(100_000);
});

test('Settings › Claude keeps each task’s model and effort, the length and the budget', async ({
  page,
}) => {
  const claude = await section(page, 'Claude');
  const why = claude.getByRole('group', { name: 'Why this ticket' });
  await why.getByLabel('Model').selectOption('claude-haiku-5-5');
  await why.getByLabel('Effort').selectOption('low');
  await claude.getByLabel('Longest answer, tokens').fill('8000');
  await claude.getByLabel('Longest answer, tokens').press('Enter');
  await claude.getByLabel('Stop Claude above a monthly budget').check();
  await expect
    .poll(async () => (await saved(page)).settings.claude)
    .toMatchObject({
      why: { model: 'claude-haiku-5-5', effort: 'low' },
      max_tokens: 8_000,
      budget_usd: 20,
    });
  // No call on the E2E data: the month is empty, its budget shown.
  await expect(claude.getByRole('status')).toContainText('$0.00 of $20.00 · 0 calls');
});

test('at 375 px, Comfortable and 140% text, Agents and Claude fit: nothing sticks out', async ({
  page,
}) => {
  const look = await section(page, 'Appearance');
  await look.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await look.getByLabel('Text size').selectOption('1.4');
  await page.setViewportSize({ width: 375, height: 740 });
  const outside = () =>
    look.evaluate((dialog) =>
      [...dialog.querySelectorAll('select, input, button, label, p, dd, table')]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
        .map((el) => `${el.tagName} ${el.textContent}`),
    );
  for (const name of ['Agents', 'Claude']) {
    await look.getByRole('tab', { name, exact: true }).click();
    await expect(look.getByRole('tab', { name, exact: true })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    await expect.poll(outside, { message: name }).toEqual([]);
  }
});
