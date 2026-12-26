import { expect, test } from '@playwright/test';

import { demoStep, RECORDING, saveDemo } from './demo.ts';
import { clearLedger, freshStart, reload } from './fixtures.ts';
import { seedLedger, seedYearEnd, taxYear } from './ledgerSeed.ts';

/**
 * The demo centre's own demo (DC1, ADR 0276), on a short list of steps (e2e/data/handoff.md).
 * `scripts/demo-videos DC` records it: 2221 to 2228.
 */

test.afterEach(saveDemo);

test('the steps that wait for you, in a window over every view', async ({ page, context }) => {
  test.setTimeout(RECORDING ? 600_000 : 120_000);
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await freshStart(page);
  const demo = page.getByRole('region', { name: 'Demo steps' });
  const phase = (name: string) => demo.getByText(name, { exact: false }).first();
  const step = (id: string) => demo.getByRole('listitem', { name: `Step ${id}` });

  await demoStep(
    page,
    '2221',
    'Ctrl+K › Demo steps (or the bar’s button): the steps only you can check, by phase, the ones with a last day first',
    async () => {
      await page.keyboard.press('Control+k');
      await page.getByRole('combobox', { name: 'Search commands' }).fill('demo steps');
      await page.keyboard.press('Enter');
      await expect(demo).toContainText('0 of 3 marked');
      // The chart's own bar has the button from 1440 px: a laptop's width.
      const width = page.viewportSize() ?? { width: 1280, height: 720 };
      await page.setViewportSize({ width: 1536, height: width.height });
      await expect(page.getByRole('button', { name: 'Demo steps', exact: true })).toBeVisible();
      await page.setViewportSize(width);
      await phase('With a last day').click();
      await expect(step('1979 [RM]')).toContainText('By 31/12');
      await expect(step('1979 [RM]').locator('[dir="rtl"]')).toContainText('להשוות את העמלה');
    },
  );

  await demoStep(
    page,
    '2222',
    'It stays beside the screen it is about: another view, and a reload, leave it as it was; drag its bar to move it',
    async () => {
      await page.getByRole('button', { name: 'Planner', exact: true }).click();
      await expect(page.getByRole('region', { name: 'Planner', exact: true })).toBeVisible();
      await expect(step('1979 [RM]')).toBeVisible();
      // The views cross-fade, and nothing on the page takes the pointer until they did.
      await page.waitForFunction(() => document.getAnimations().length === 0);
      const at = await demo.boundingBox();
      if (at === null) throw new Error('no window');
      await demo.getByRole('button', { name: 'Move the window' }).hover();
      await page.mouse.down();
      await page.mouse.move(at.x - 300, at.y + 100, { steps: 6 });
      await page.mouse.up();
      const corner = async () => {
        const box = await demo.boundingBox();
        return box && [Math.round(box.x - at.x), Math.round(box.y - at.y)];
      };
      await expect.poll(async () => (await corner())?.[0]).toBeLessThan(-280);
      const moved = await corner();
      expect(moved?.[1]).toBeGreaterThan(60);
      await reload(page);
      await expect.poll(corner).toEqual(moved);
      await demo.getByRole('button', { name: 'Fold the window' }).click();
      await expect(demo.getByRole('combobox', { name: 'Which steps' })).toHaveCount(0);
      await demo.getByRole('button', { name: 'Unfold the window' }).click();
    },
  );

  await demoStep(
    page,
    '2223',
    'Passed, or Failed with a note: kept, and counted by phase',
    async () => {
      await phase('Phase ER').click();
      await step('2002 [ER3]').getByRole('button', { name: 'Passed' }).click();
      await phase('Phase RM').click();
      const cpi = step('1981 [RM]');
      await expect(cpi.locator('pre')).toHaveCSS('direction', 'ltr');
      await cpi.getByRole('button', { name: 'Add a note' }).click();
      await cpi.getByRole('textbox', { name: 'Note' }).fill('הפלט ריק');
      await cpi.getByRole('button', { name: 'Failed' }).click();
      await expect(demo).toContainText('2 of 3 marked');
      await expect
        .poll(async () => {
          const kept = (await (await page.request.get('/api/marks')).json()) as object[];
          return kept.length === 2 ? kept.at(-1) : null;
        })
        .toMatchObject({ id: '1981 [RM]', result: 'failed', note: 'הפלט ריק' });
    },
  );

  await demoStep(
    page,
    '2224',
    'The other kinds are one choice away, and what you marked can be hidden',
    async () => {
      const which = demo.getByRole('combobox', { name: 'Which steps' });
      await which.selectOption('All steps (7)');
      await phase('Phase ER').click();
      await expect(step('2001 [ER3]')).toContainText('Prepares the next steps');
      await demo.getByRole('checkbox', { name: 'Hide the marked' }).check();
      await expect(step('2002 [ER3]')).toHaveCount(0);
      await demo.getByRole('checkbox', { name: 'Hide the marked' }).uncheck();
      await which.selectOption('Only you can check (3)');
    },
  );

  await demoStep(
    page,
    '2225',
    'Run the demo day: the checks on your data run while you work, and each verdict lands beside its step',
    async () => {
      await demo.getByRole('button', { name: 'Run the demo day' }).click();
      await expect(demo.getByText(/[1-9]\d* of \d+ checks done…$/)).toBeVisible({
        timeout: 60_000,
      });
      await demo.getByRole('button', { name: 'Stop the demo day' }).click();
      await expect(
        demo.getByText(/^Demo day: \d+ PASS, \d+ FAIL, \d+ SKIP, stopped after/),
      ).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2226',
    'Report: read it before it is copied, with or without your notes, then paste it to Claude',
    async () => {
      await demo.getByRole('button', { name: 'Report', exact: true }).click();
      const preview = demo.getByLabel('The report');
      await expect(preview).toContainText('1 passed, 1 failed, of 7 open steps.');
      await expect(preview).toContainText('- 1981 [RM]: הפלט ריק');
      await demo.getByRole('checkbox', { name: 'Include my notes' }).uncheck();
      await expect(preview).not.toContainText('הפלט ריק');
      await demo.getByRole('button', { name: 'Copy the report' }).click();
      await expect(page.getByText('Copied the demo report')).toBeVisible();
      const copied = await page.evaluate(() => navigator.clipboard.readText());
      expect(copied.replaceAll('\r\n', '\n')).toBe(await preview.textContent());
      await demo.getByRole('button', { name: 'Close' }).click();
      await expect(demo).toHaveCount(0);
    },
  );
});

test('what to ask the bank before a sale in December', async ({ page }) => {
  test.setTimeout(RECORDING ? 600_000 : 60_000);
  await freshStart(page);
  await seedYearEnd(page, await seedLedger(page));
  const year = String(taxYear());
  const list = page.getByRole('group', {
    name: "Check with your bank before this year's last sales",
  });
  const told = page.getByRole('button', { name: /holdings at a loss would lower/ });
  try {
    await page.clock.setFixedTime(new Date(`${year}-12-05T10:00:00Z`));
    await page.goto('/#/portfolio/income');
    await reload(page);
    await demoStep(
      page,
      '2227',
      'Portfolio › Income & tax, in December: three things to ask your bank, ticked and kept for the year',
      async () => {
        await expect(list.getByRole('checkbox')).toHaveCount(3);
        const fee = list.getByRole('checkbox', { name: /^The fee/ });
        await fee.click();
        await expect(fee).toBeChecked();
        await expect
          .poll(async () => (await (await page.request.get('/api/marks')).json()) as unknown)
          .toMatchObject([{ id: `bank ${year} fee`, result: 'passed' }]);
      },
    );
    await demoStep(page, '2228', 'Today’s line says how many of them are left', async () => {
      await page.goto('/#/today');
      await expect(told).toContainText('2 checks left with your bank');
      await told.click();
      await expect(list.getByRole('checkbox', { name: /^The fee/ })).toBeChecked();
    });
    await page.clock.setFixedTime(new Date(`${year}-11-30T10:00:00Z`));
    await reload(page);
    await expect(page.getByRole('region', { name: 'Year-end list' })).toBeVisible();
    await expect(list).toHaveCount(0); // in December only
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
});
