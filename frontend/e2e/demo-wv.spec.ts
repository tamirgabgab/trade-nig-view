import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, crosshairTo, freshStart, openTab } from './fixtures.ts';
import { LANES } from './guideWalk.ts';
import { seedDecisions, seedLedger } from './ledgerSeed.ts';

/**
 * Phase WV's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos WV` records it. WV1 (ADR 0258): 2073 to 2079. WV2 (ADR 0260): 2096 to 2101.
 * WV3 (ADR 0263): 2115 to 2121. WV4 (ADR 0267): 2137 to 2142. WV5 (ADR 0268): 2148 to 2152.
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

test('Ctrl+K reaches what you saved, and works a sum out (WV3)', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  const palette = page.getByRole('dialog', { name: 'Command palette' });
  const field = palette.getByRole('combobox', { name: 'Search commands' });
  const look = async (text: string) => {
    await page.keyboard.press('Control+k');
    await field.fill(text);
  };

  await demoStep(
    page,
    '2115',
    'Ctrl+K, a tab of the Portfolio: Enter opens the page on it',
    async () => {
      await look('stress');
      await expect(palette.getByRole('option').first()).toHaveText('Portfolio › Stress');
      await page.keyboard.press('Enter');
      await expect(page).toHaveURL(/#\/portfolio\/stress$/);
      await expect(page.getByRole('tab', { name: 'Stress' })).toHaveAttribute(
        'aria-selected',
        'true',
      );
    },
  );

  await demoStep(
    page,
    '2116',
    'What you saved, each kind under its own heading: your note on a symbol opens',
    async () => {
      await page.request.put('/api/symbol-notes/MSFT', { data: { note: 'cloud margin' } });
      await page.reload();
      await look('cloud margin');
      await expect(palette.getByRole('group', { name: 'Notes' })).toBeVisible();
      await page.keyboard.press('Enter');
      const note = page.getByRole('dialog', { name: /MSFT/ });
      await expect(note.getByRole('textbox')).toHaveValue('cloud margin');
      await page.request.delete('/api/symbol-notes/MSFT'); // the e2e backend is shared
      await page.keyboard.press('Escape');
      await expect(note).toBeHidden();
    },
  );

  await demoStep(
    page,
    '2117',
    'A sum in Ctrl+K: 100 shares of AAPL in shekels, with the price and the rate it used',
    async () => {
      await look('aapl*100 in ₪');
      const answer = palette.getByRole('option').first();
      await expect(answer).toContainText(/= ₪[\d,]+\.\d\d/);
      await expect(answer).toContainText(/AAPL \$23\.56/);
      await expect(answer).toContainText('Enter copies it');
      await page.keyboard.press('Escape');
    },
  );
});

test('one action on several symbols (WV3)', async ({ page }) => {
  await freshStart(page);
  const row = (symbol: string) => page.locator(`tr[data-symbol="${symbol}"]`);
  const bar = page.getByRole('toolbar', { name: 'Selected symbols' });
  const count = bar.getByRole('status');

  await demoStep(
    page,
    '2118',
    'Ctrl+click picks a row, Shift+click a range; the chart stays where it was',
    async () => {
      await expect(row('SPY')).toContainText('330.51'); // the prices are in: the rows stand still
      const before = await row('MSFT').boundingBox();
      await row('SPY').click({ modifiers: ['Control'] });
      await row('MSFT').click({ modifiers: ['Shift'] });
      await expect(count).toHaveText('4 selected');
      expect(await row('MSFT').boundingBox()).toEqual(before);
      await row('AAPL').click({ modifiers: ['Control'] });
      await expect(count).toHaveText('3 selected');
      expect((await bar.boundingBox())?.height).toBeLessThan(45); // one line in the 320 px panel
      await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
    },
  );

  await demoStep(
    page,
    '2119',
    'Compare: the picked ones against the chart’s symbol, instead of the lines before',
    async () => {
      await bar.getByRole('button', { name: 'Compare' }).click();
      const compared = page.getByRole('list', { name: 'Compared symbols' });
      await expect(compared.getByRole('listitem')).toHaveCount(3);
      await page.getByRole('button', { name: 'Undo', exact: true }).click();
      await expect(compared).toHaveCount(0);
    },
  );

  await demoStep(page, '2120', 'Add to…: a new watchlist of them, which opens', async () => {
    await bar.getByRole('button', { name: 'Add to…' }).click();
    await page.getByRole('menuitem', { name: 'New watchlist…' }).click();
    const dialog = page.getByRole('dialog', { name: /^Create a watchlist of/ });
    await dialog.getByRole('textbox').fill('Picked');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('grid', { name: 'Picked' }).getByRole('checkbox')).toHaveCount(3);
  });

  await demoStep(
    page,
    '2121',
    'Alerts…: 3% above each one’s own price, created together; Undo takes all of them off',
    async () => {
      await row('SPY').click({ modifiers: ['Control'] });
      await row('MSFT').click({ modifiers: ['Shift'] });
      await bar.getByRole('button', { name: 'Alerts…' }).click();
      const dialog = page.getByRole('dialog', { name: /^Create alerts on SPY/ });
      await dialog.getByRole('combobox', { name: 'Alert' }).selectOption('distance');
      await expect(dialog.getByRole('row', { name: /^SPY / })).toContainText('340.43');
      await dialog.getByRole('button', { name: 'Create 3 alerts' }).click();
      const saved = async () =>
        ((await (await page.request.get('/api/alerts')).json()) as { alerts: unknown[] }).alerts
          .length;
      await expect.poll(saved).toBe(3);
      await page.getByRole('button', { name: 'Undo', exact: true }).click();
      await expect.poll(saved).toBe(0);
    },
  );
});

test('the wall: every symbol of a list as a small chart (WV4)', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  await page.reload(); // written past the page
  const cards = page.getByRole('list', { name: /^Charts: / }).getByRole('listitem');
  const names = () => cards.locator('strong').allInnerTexts();
  const card = (name: string) => cards.filter({ hasText: name });
  /** The change over the range on each card, in percent, as they stand. */
  const changes = async () =>
    (await cards.allInnerTexts()).map((text) =>
      Number(/\d[MY]\s([+−]?[\d.,]+)%/.exec(text)?.[1]?.replace('−', '-').replace(',', '')),
    );

  await demoStep(
    page,
    '2137',
    'Wall, above the watchlist: each of its symbols as a small chart, with today and six months',
    async () => {
      await page.getByRole('button', { name: 'Wall', exact: true }).click();
      await expect(page).toHaveURL(/#\/wall$/);
      await expect(cards.locator('svg')).toHaveCount(6);
      await expect(card('AAPL')).toContainText('+0.77%');
      await expect(card('AAPL')).toContainText('6M +6.00%');
    },
  );

  await demoStep(
    page,
    '2138',
    'The range is of all the cards: candles at 3M, a line again at 1Y',
    async () => {
      const bodies = card('AAPL').locator('path[data-body]');
      await page.getByRole('radio', { name: '3M' }).click();
      await expect(card('AAPL')).toContainText('3M +21.88%');
      await expect(bodies).toHaveCount(2);
      await page.getByRole('radio', { name: '1Y' }).click();
      await expect(card('AAPL')).toContainText('1Y +42.08%');
      await expect(bodies).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2139',
    'Change over 1Y puts the strongest first; Same scale sets them all on one scale of percent',
    async () => {
      await page.getByRole('combobox', { name: 'Sort' }).selectOption('Change over 1Y');
      await expect.poll(async () => (await names())[0]).toBe('BTC');
      const sorted = await changes();
      expect(sorted).toEqual([...sorted].sort((a, b) => b - a));
      await page.getByRole('button', { name: 'Same scale' }).click();
      await expect(cards.locator('path[stroke-dasharray], [class*="start"]')).toHaveCount(6);
      await page.getByRole('button', { name: 'Same scale' }).click();
      await page.getByRole('combobox', { name: 'Sort' }).selectOption('List order');
    },
  );

  await demoStep(page, '2140', 'Large, Medium, Small: fewer cards a row, or more', async () => {
    const width = async () => (await cards.first().boundingBox())?.width ?? 0;
    const wide: number[] = [];
    for (const size of ['Large', 'Medium', 'Small']) {
      await page.getByRole('radio', { name: size }).click();
      wide.push(await width());
    }
    expect(wide).toEqual([...wide].sort((a, b) => b - a));
    expect(new Set(wide).size).toBe(3);
    await page.getByRole('radio', { name: 'Medium' }).click();
  });

  await demoStep(
    page,
    '2141',
    'All holdings on the wall, with the average cost on each; Hide amounts takes it off',
    async () => {
      await page.getByRole('combobox', { name: 'List' }).selectOption('All holdings');
      await expect(cards).toHaveCount(2);
      await expect(card('AAPL').getByText(/^Cost/)).toBeVisible();
      await page.getByRole('button', { name: 'Hide amounts' }).click();
      await expect(cards.getByText(/^Cost/)).toHaveCount(0);
      await page.getByRole('button', { name: 'Hide amounts' }).click();
    },
  );

  await demoStep(
    page,
    '2142',
    'Ctrl+click two cards and Wall: those two alone; a click on one opens its daily chart',
    async () => {
      await page.getByRole('combobox', { name: 'List' }).selectOption('Default');
      await card('NVDA').click({ modifiers: ['Control'] });
      await card('MSFT').click({ modifiers: ['Control'] });
      await page
        .getByRole('toolbar', { name: 'Selected symbols' })
        .getByRole('button', { name: 'Wall' })
        .click();
      await expect(cards).toHaveCount(2);
      await card('MSFT').click();
      await expect(page.getByLabel('Price legend')).toContainText('Microsoft Corporation');
    },
  );
  await clearLedger(page);
});

test('the days of the portfolio, and the way of its money (WV5)', async ({ page }) => {
  await freshStart(page);
  await seedDecisions(page);
  const days = page.getByRole('region', { name: 'Day by day' });
  const way = page.getByRole('region', { name: 'Where the value comes from' });
  /** The chart's steps as it says them: "Put in ₪293,620.00" as ['Put in', 293620]. */
  const steps = async () => {
    const said = (await way.getByRole('img').getAttribute('aria-label')) ?? '';
    return [...said.matchAll(/([^₪$]+?) ([+−]?)[₪$]([\d,]+\.\d\d)(?:, |$)/g)].map(
      (m): readonly [string, number] => [
        m[1] ?? '',
        (m[2] === '−' ? -1 : 1) * Number(m[3]?.replaceAll(',', '')),
      ],
    );
  };
  const step = async (name: string) => (await steps()).find(([label]) => label === name)?.[1] ?? 0;

  await demoStep(
    page,
    '2148',
    'Performance, Day by day: a square a day by its return, and each month under its own',
    async () => {
      await page.goto('/#/portfolio/performance');
      await expect(days.locator('rect').first()).toBeVisible();
      await days.scrollIntoViewIfNeeded();
      expect(await days.locator('rect').count()).toBeGreaterThan(200);
      await expect(days).toContainText(/Days up \d+, down \d+; best \+[\d.]+% on /);
      // Under January to the last month, a return each.
      expect(await days.locator('text[data-dir]').count()).toBeGreaterThan(9);
    },
  );

  await demoStep(
    page,
    '2149',
    'Another year: the day a fund’s balance was typed has a frame, and is not the best day',
    async () => {
      await days.getByRole('combobox', { name: 'Year' }).selectOption('2025');
      const framed = days.locator('rect[data-marked]');
      await expect(framed).toHaveCount(1);
      await expect(framed.locator('title')).toHaveText(
        /^31\/12\/2025: .* \(.*₪.*\), with what a balance typed on this day corrected$/,
      );
      await expect(days).not.toContainText('best +2.82% on 31/12/2025');
      await expect(days).toContainText('A framed day had a balance typed in');
    },
  );

  await demoStep(
    page,
    '2150',
    'A deposit colours nothing: 10,000 dollars came in on 2 June 2025',
    async () => {
      const title = await days.locator('title', { hasText: /^02\/06\/2025: / }).textContent();
      expect(Math.abs(Number(/([+−]?)([\d.]+)%/.exec(title ?? '')?.[2]))).toBeLessThan(3);
    },
  );

  await demoStep(
    page,
    '2151',
    'Decisions, Where the value comes from: from the money put in to the value, a step a cause',
    async () => {
      await page.goto('/#/portfolio/decisions');
      await expect(way.getByRole('img')).toBeVisible();
      await way.scrollIntoViewIfNeeded();
      const all = await steps();
      const at = all.findIndex(([label]) => label === 'Value');
      const sum = all.slice(0, at).reduce((total, [, amount]) => total + amount, 0);
      expect(sum).toBeCloseTo(all[at]?.[1] ?? 0, 1);
      // And on to what is left after a sale of everything today, its tax off.
      const left = await step('Left after that sale');
      expect(await step('Tax if all were sold today')).toBeLessThan(0);
      expect(left).toBeLessThan(await step('Value'));
    },
  );

  await demoStep(
    page,
    '2152',
    'Year to date: the way starts at the value before 1 January and ends at the same value',
    async () => {
      const value = await step('Value');
      await page
        .getByRole('radiogroup', { name: 'Period' })
        .getByRole('radio', { name: 'Year to date' })
        .click();
      await expect(way).toContainText(/Value before 01\/01\/\d{4}/);
      await expect.poll(() => step('Value')).toBeCloseTo(value, 1);
    },
  );
  await clearLedger(page);
});
