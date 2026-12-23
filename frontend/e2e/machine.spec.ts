import { expect, type Page, test } from '@playwright/test';

import { freshStart, openTab } from './fixtures.ts';

// LK14 (ADR 0240): a watcher whose rule is a state machine, written in a form: the fields of what
// is picked in its drawing (LK15).

/** The Create watcher dialog on the state machine's fields. */
async function openMachine(page: Page) {
  await openTab(page, 'Alerts');
  await page.getByRole('tab', { name: 'Watchers' }).click();
  await page.getByRole('button', { name: 'Create watcher' }).first().click();
  const dialog = page.getByRole('dialog', { name: 'Create watcher' });
  await dialog.getByRole('combobox', { name: 'Watcher rule kind' }).selectOption('machine');
  const pick = (part: string) =>
    dialog.getByRole('group', { name: 'State machine' }).locator(`[data-part="${part}"]`).click();
  return { dialog, pick };
}

test('LK14: a template’s machine: its form, its place on the Watch board, a copy of it', async ({
  page,
}) => {
  await freshStart(page);
  const { dialog, pick } = await openMachine(page);
  // A state machine's own fields: no Re-arm, Held for or Cooldown.
  await expect(dialog.getByRole('combobox', { name: 'Watcher trigger' })).toBeHidden();
  await dialog
    .getByRole('combobox', { name: 'Watcher template' })
    .selectOption({ label: 'Breakout, pullback, continuation (20-bar high)' });
  await pick('3');
  await expect(dialog.getByRole('textbox', { name: 'State 3 name' })).toHaveValue('Continuation');
  await pick('cancel when');
  await expect(dialog.getByRole('textbox', { name: 'Cancel condition' })).toHaveValue(
    'close < @level * 0.97',
  );
  await pick('2');
  const second = dialog.getByRole('group', { name: 'State 2', exact: true });
  await expect(second).toContainText('A price');
  await expect(dialog.getByText('unknown', { exact: false })).toBeHidden();
  await page.screenshot({ path: 'test-results/machine-form.png' });

  // The full editor knows what the states remember.
  await second.getByRole('button', { name: 'Edit State 2 row 1 condition' }).click();
  const editor = page.getByRole('dialog', { name: 'Expression', exact: true });
  const text = editor.getByRole('textbox', { name: 'Expression text' });
  await text.fill('close > @to');
  await expect(
    editor.getByRole('list', { name: 'Suggestions' }).getByRole('button', { name: '@top' }),
  ).toBeVisible();
  await text.press('Tab');
  await expect(text).toHaveValue('close > @top');
  await expect(editor.getByRole('group', { name: 'Schematic of the expression' })).toContainText(
    '@top',
  );
  await page.screenshot({ path: 'test-results/machine-editor.png' });
  await editor.getByRole('button', { name: 'Use expression' }).click();

  await dialog.getByRole('button', { name: 'Create watcher' }).click();
  await expect(page.getByText(/Created watcher: Breakout, pullback, continuation/)).toBeVisible();
  const item = page.locator('#side-panel').getByText(/a machine of 3 states/);
  await expect(item).toBeVisible();
  try {
    await page.keyboard.press('Alt+Shift+8');
    const row = page
      .getByRole('region', { name: 'Watch board rows' })
      .getByRole('row')
      .filter({ hasText: 'AAPL' });
    const state = row.getByRole('button', {
      name: /^(Idle|(Breakout|Pullback|Continuation) \(\d+ bars? left\))$/,
    });
    await state.click();
    const detail = page.getByRole('region', { name: /continuation on AAPL$/ });
    await expect(detail).toContainText(/In (Idle: it waits|\w+, entered)/);
    await page.screenshot({ path: 'test-results/machine-board.png' });
  } finally {
    const { alerts } = (await (await page.request.get('/api/alerts')).json()) as {
      alerts: { id: string }[];
    };
    for (const { id } of alerts) await page.request.delete(`/api/alerts/${id}`);
  }
});

test('LK14: a machine written by hand; what is missing or wrong is said by its place', async ({
  page,
}) => {
  await freshStart(page);
  const { dialog, pick } = await openMachine(page);
  const box = (name: string) => dialog.getByRole('textbox', { name, exact: true });
  const create = dialog.getByRole('button', { name: 'Create watcher' });
  await create.click();
  await expect(dialog.getByRole('alert')).toHaveText('Idle, row 1 is empty');
  await box('Idle row 1 condition').fill('close > @entry_low');
  await expect(dialog.getByRole('group', { name: 'Idle', exact: true })).toContainText('Column 9');
  await box('Idle row 1 condition').fill('close > open');

  await dialog.getByRole('button', { name: 'Add a state' }).click();
  await box('State 2 name').fill('Hold');
  await create.click();
  // The server's own check: nothing goes to the new state.
  await expect(dialog.getByRole('alert')).toContainText('Hold');
  await page.screenshot({ path: 'test-results/machine-error.png' });
  await pick('1');
  await dialog.getByRole('button', { name: 'Remove state 1' }).click();
  await expect(dialog.getByRole('combobox', { name: 'Idle row 1 goes to' })).toHaveValue('');
  await create.click();
  await expect(dialog.getByRole('alert')).toContainText('Idle, row 1 went to a state that is');
});
