import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, crosshairTo, freshStart, openTab } from './fixtures.ts';
import { LANES } from './guideWalk.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * Phase WV's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos WV` records it. WV1 (ADR 0258): 2073 to 2079. WV2 (ADR 0260): 2096 to 2101.
 */

test.afterEach(saveDemo);

const find = (page: Page) => page.getByRole('search', { name: 'Find on the chart' });
const status = (page: Page) => find(page).getByRole('status');
/** "47 of 55 · 20/01/2025" as [47, 55, '2025-01-20']. */
async function place(page: Page): Promise<[number, number, string]> {
  await expect(status(page)).toHaveText(/^\d+ of \d+( so far)? · \d\d\/\d\d\/\d{4}$/);
  const m = /^(\d+) of (\d+).* (\d\d)\/(\d\d)\/(\d{4})$/.exec(
    (await status(page).textContent()) ?? '',
  );
  return [Number(m?.[1]), Number(m?.[2]), `${m?.[5] ?? ''}-${m?.[4] ?? ''}-${m?.[3] ?? ''}`];
}

test('find where a condition became true, and a replay that runs until it (WV1)', async ({
  page,
}) => {
  await freshStart(page);
  let all = 0;
  let third = '';

  await demoStep(
    page,
    '2073',
    'Ctrl+F on the chart, rsi(14) < 30 and Enter: how many times it became true, and the newest',
    async () => {
      await page.getByTestId('chart-canvas').click({ position: { x: 300, y: 200 } });
      await page.keyboard.press('Control+f');
      await page.keyboard.type('rsi(14) < 30');
      await expect(status(page)).toHaveText(/^\d+ found$/);
      await page.keyboard.press('Enter');
      const [at, of] = await place(page);
      expect(at).toBe(of);
      all = of;
    },
  );

  await demoStep(
    page,
    '2074',
    'Shift+Enter goes to the one before, over the whole history; its bar is tinted on the chart',
    async () => {
      let before = (await place(page))[2];
      for (let k = 1; k <= 3; k++) {
        await page.keyboard.press('Shift+Enter');
        await expect(status(page)).toContainText(`${String(all - k)} of ${String(all)} · `);
        const [, , day] = await place(page);
        expect(day < before).toBe(true);
        before = day;
      }
      third = before;
    },
  );

  const replay = page.getByRole('toolbar', { name: 'Bar replay' });
  await demoStep(
    page,
    '2075',
    'In a bar replay Find knows its bars alone: "so far", and nothing about what comes later',
    async () => {
      await page.getByRole('button', { name: 'Replay', exact: true }).click();
      const [year, month] = third.split('-').map(Number);
      await replay.getByRole('button', { name: /^Start date/ }).click();
      const calendar = page.getByRole('dialog', { name: 'Start date' });
      // The month before the third from the end.
      const from = new Date(Date.UTC(year ?? 0, (month ?? 1) - 2, 1));
      await calendar
        .getByRole('combobox', { name: 'Year' })
        .selectOption(String(from.getUTCFullYear()));
      await calendar.getByRole('combobox', { name: 'Month' }).selectOption({
        index: from.getUTCMonth(),
      });
      await calendar
        .getByRole('button', { name: /^\d\d\/\d\d\/\d{4}$/, disabled: false })
        .first()
        .click();
      await expect(status(page)).toHaveText(/^\d+ so far$/);
      expect(parseInt((await status(page).textContent()) ?? '', 10)).toBeLessThan(all - 3);
    },
  );

  await demoStep(
    page,
    '2076',
    'Play runs and pauses by itself on the bar where the condition becomes true',
    async () => {
      await replay.getByLabel('Replay speed').selectOption('10');
      await replay.getByRole('button', { name: 'Play', exact: true }).click();
      await expect(page.getByText('Paused: the condition became true')).toBeVisible({
        timeout: 20_000,
      });
      await expect(replay.getByRole('button', { name: 'Play', exact: true })).toBeVisible();
      const [at, of, day] = await place(page);
      expect(at).toBe(of); // the newest so far is the bar it stands on
      const [y, m, d] = day.split('-');
      const stands = `Start date: ${d ?? ''}/${m ?? ''}/${y ?? ''}`;
      await expect(replay.getByRole('button', { name: stands })).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2077',
    'Run to the next one goes straight there; the flag on the replay bar hides and shows Find',
    async () => {
      const [, before, day] = await place(page);
      await find(page).getByRole('button', { name: 'Run to the next one' }).click();
      await expect(status(page)).toContainText(
        `${String(before + 1)} of ${String(before + 1)} so far`,
      );
      expect((await place(page))[2] > day).toBe(true);
      const flag = replay.getByRole('button', { name: 'Run until a condition' });
      await flag.click();
      await expect(find(page)).toBeHidden();
      await flag.click();
      await expect(find(page)).toBeVisible();
      await replay.getByRole('button', { name: 'Exit replay' }).click();
      await expect(status(page)).toHaveText(/^\d+ of \d+ · /);
    },
  );
});

test("a watcher's firings one by one, and gains with their sign (WV1)", async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  try {
    await demoStep(
      page,
      '2078',
      "The Logic analyzer's magnifier goes through its watcher's firings",
      async () => {
        await openTab(page, 'Watch board');
        await page
          .getByRole('region', { name: 'Watch board rows' })
          .getByRole('row')
          .filter({ hasText: 'Dip or trend' })
          .getByRole('button', { name: 'Logic analyzer: Dip or trend on AAPL' })
          .click();
        const lanes = page.getByRole('region', { name: 'Logic analyzer' });
        await lanes.getByRole('button', { name: 'Find its firings' }).click();
        await expect(
          find(page).getByRole('radio', { name: 'Firings of Dip or trend' }),
        ).toBeChecked();
        await expect(status(page)).toHaveText(/^\d+ found$/);
        await find(page).getByRole('button', { name: 'Previous one' }).click();
        const [at, of] = await place(page);
        expect(at).toBe(of);
        await find(page).getByRole('button', { name: 'Previous one' }).click();
        await expect(status(page)).toContainText(`${String(of - 1)} of ${String(of)} · `);
        await find(page).getByRole('button', { name: 'Close Find' }).click();
        await lanes.getByRole('button', { name: 'Close the Logic analyzer' }).click();
      },
    );

    await demoStep(
      page,
      '2079',
      'Portfolio: a gain is written with its sign in the headline and on every holding',
      async () => {
        await openTab(page, 'Portfolio');
        const holdings = page
          .getByRole('region', { name: 'Portfolio', exact: true })
          .getByRole('table', { name: 'Holdings' });
        const row = holdings.getByRole('row').filter({ hasText: 'AAPL' });
        for (const cell of await row.locator('[data-dir]').allTextContents())
          expect(cell).toMatch(/^[+−]/);
      },
    );
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
    await clearLedger(page);
  }
});

test('two cursors with the difference between them (WV2)', async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const canvas = page.getByTestId('chart-canvas');
  const cursors = page.getByRole('region', { name: 'Cursors' });
  const day = (name: 'A' | 'B') => cursors.getByLabel(`Cursor ${name}`, { exact: true });

  await demoStep(
    page,
    '2096',
    'The menu of a bar places cursor A, then B: the Data window has every value at both, and B − A',
    async () => {
      for (const [name, x] of [
        ['A', 300],
        ['B', 600],
      ] as const) {
        await canvas.click({ button: 'right', position: { x, y: 200 } });
        await page.getByRole('menuitem', { name: `Place cursor ${name} here` }).click();
      }
      await expect(cursors).toContainText(/\d+ bars, \d+ days/);
      await expect(cursors.getByRole('row', { name: /^Close/ }).getByRole('cell')).toHaveCount(3);
    },
  );

  await demoStep(
    page,
    '2097',
    'A dragged line moves its cursor bar by bar, and the arrows beside its date one bar at a time',
    async () => {
      const before = await day('A').inputValue();
      const box = await canvas.boundingBox();
      if (box === null) throw new Error('no canvas');
      await page.mouse.move(box.x + 300, box.y + 260);
      await expect(canvas).toHaveCSS('cursor', 'ew-resize');
      await page.mouse.down();
      await page.mouse.move(box.x + 400, box.y + 260, { steps: 8 });
      await page.mouse.up();
      await expect(day('A')).not.toHaveValue(before);
      const dragged = await day('A').inputValue();
      await cursors.getByRole('button', { name: 'Cursor A one bar back' }).click();
      await expect(day('A')).not.toHaveValue(dragged);
    },
  );

  await demoStep(
    page,
    '2098',
    'Another symbol: the cursors stay on their dates, with its values',
    async () => {
      const dates = [await day('A').inputValue(), await day('B').inputValue()];
      await openTab(page, 'Watchlist');
      await page.locator('tr[data-symbol="MSFT"]').click();
      await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
      await openTab(page, 'Data window');
      await expect(cursors.getByRole('table')).toBeVisible();
      expect([await day('A').inputValue(), await day('B').inputValue()]).toEqual(dates);
    },
  );
});

test('an earlier period over the chart (WV2)', async ({ page }) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const periods = page.getByRole('list', { name: 'Earlier periods' });
  const dialog = page.getByRole('dialog', { name: 'An earlier period over AAPL' });
  const open = async () => {
    await page.getByRole('button', { name: 'Compare with another symbol' }).click();
    await page.getByRole('button', { name: 'An earlier period of AAPL…' }).click();
  };

  await demoStep(
    page,
    '2099',
    'Compare, An earlier period: last year over this one, dashed past the last bar',
    async () => {
      await open();
      await dialog.getByRole('button', { name: 'Draw the period' }).click();
      await expect(periods).toContainText(/2025.*, now [+−]\d+\.\d\d%/);
    },
  );

  await demoStep(
    page,
    '2100',
    'Under the crosshair the legend has the date of the old bar drawn there, and both changes',
    async () => {
      const last = await periods.textContent();
      await crosshairTo(page, 400, 300);
      await expect(periods).not.toHaveText(last ?? '');
      await expect(periods).toContainText(/\d\d\/\d\d\/2025 [+−]?\d+\.\d\d%, now/);
    },
  );

  await demoStep(
    page,
    '2101',
    'Exact dates draw a second one; two is the most, and the cross takes one off',
    async () => {
      await open();
      const first = dialog.getByRole('textbox', { name: 'First day' });
      await first.fill('03/06/2024');
      await first.press('Tab');
      await dialog.getByRole('textbox', { name: 'Last day (optional)' }).fill('');
      const over = dialog.getByRole('textbox', { name: 'Drawn from' });
      await over.fill('01/06/2026');
      await over.press('Tab');
      await dialog.getByRole('button', { name: 'Draw the period' }).click();
      await expect(periods.getByRole('listitem')).toHaveCount(2);
      await periods.getByRole('button', { name: 'Remove the period 2025' }).click();
      await expect(periods.getByRole('listitem')).toHaveCount(1);
    },
  );
});
