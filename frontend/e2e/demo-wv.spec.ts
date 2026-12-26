import { expect, test, type Locator, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearLedger, crosshairTo, freshStart, openTab, reload } from './fixtures.ts';
import { LANES } from './guideWalk.ts';
import { seedDecisions, seedLedger } from './ledgerSeed.ts';

/**
 * Phase WV's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos WV` records it. WV1 (ADR 0258): 2073 to 2079. WV2 (ADR 0260): 2096 to 2101.
 * WV3 (ADR 0263): 2115 to 2121. WV4 (ADR 0267): 2137 to 2142. WV5 (ADR 0268): 2148 to 2152.
 * WV6 (ADR 0270): 2165 to 2171. WV7 (ADR 0272): 2181 to 2187. WV8 (ADR 0273): 2191 to 2196.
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
    await page.getByRole('toolbar', { name: 'App toolbar' }).waitFor(); // after a reload: no app, no key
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
    'Performance, Day by day, the year 2025: a square a day by its return, and each month’s under it',
    async () => {
      await page.goto('/#/portfolio/performance');
      await expect(days.locator('rect').first()).toBeVisible();
      await days.scrollIntoViewIfNeeded();
      // A whole year, whatever today is.
      await days.getByRole('combobox', { name: 'Year' }).selectOption('2025');
      expect(await days.locator('rect').count()).toBeGreaterThan(250);
      await expect(days).toContainText(/Days up \d+, down \d+; best \+[\d.]+% on /);
      await expect(days.locator('text[data-dir]')).toHaveCount(12);
    },
  );

  await demoStep(
    page,
    '2149',
    'The day a fund’s balance was typed has a frame, and is not the best day',
    async () => {
      const framed = days.locator('rect[data-marked]');
      await expect(framed).toHaveCount(1);
      await expect(framed.locator('title')).toHaveText(
        /^31\/12\/2025: .* \(.*₪.*\), with what a balance typed on this day corrected$/,
      );
      await expect(days).not.toContainText(/% on 31\/12\/2025/);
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

test('the page of a day (WV6)', async ({ page }) => {
  await freshStart(page);
  await seedDecisions(page);
  const day = page.getByRole('region', { name: 'Day', exact: true });
  const mine = day.getByRole('group', { name: 'Your portfolio', exact: true });
  const moved = day.getByRole('table', { name: 'What moved it' });
  const days = page.getByRole('region', { name: 'Day by day' });
  const square = (date: string) =>
    days.locator('rect', { has: page.locator('title', { hasText: new RegExp(`^${date}: `) }) });
  /** "−₪1,234.50" as -1234.5. */
  const amount = (text: string | null) => {
    const m = /([+−]?)[₪$]([\d,]+\.\d\d)/.exec(text ?? '');
    return (m?.[1] === '−' ? -1 : 1) * Number((m?.[2] ?? 'none').replaceAll(',', ''));
  };
  const open = async (date: string) => {
    await page.goto(`/#/day/${date}`);
    await expect(day.getByRole('group', { name: 'Your note' })).toBeVisible();
  };

  await demoStep(
    page,
    '2165',
    'Portfolio, Performance: a click on a day’s square opens the page of that day, with its amount',
    async () => {
      await page.goto('/#/portfolio/performance');
      await days.getByRole('combobox', { name: 'Year' }).selectOption('2025');
      const picked = square('07/04/2025');
      const said = (await picked.locator('title').textContent()) ?? '';
      await picked.scrollIntoViewIfNeeded();
      await picked.click();
      await expect(page).toHaveURL(/#\/day\/2025-04-07$/);
      await expect(day.getByRole('heading', { name: 'Mon 07/04/2025' })).toBeVisible();
      await expect(mine).toContainText(/[+−]₪/);
      expect(amount(await mine.textContent())).toBeCloseTo(amount(said), 2);
    },
  );

  await demoStep(
    page,
    '2166',
    'What moved it: a line a holding and one for the dollar, and together they are the day',
    async () => {
      const made = await Promise.all(
        (await moved.locator('tbody tr').all()).map(async (row) =>
          amount(await row.locator('td').nth(1).textContent()),
        ),
      );
      const total = made.pop() ?? Number.NaN;
      expect(made.length).toBeGreaterThan(1);
      expect(Math.abs(made.reduce((sum, x) => sum + x, 0) - total)).toBeLessThan(0.03);
      await expect(day.getByRole('group', { name: /^What you did/ })).toContainText('Sell AAPL');
      // Back: the squares again, on the year that was open.
      await page.goBack();
      await expect(days.getByRole('combobox', { name: 'Year' })).toHaveValue('2025');
    },
  );

  await demoStep(
    page,
    '2167',
    'A day with a deposit says what you put in, and does not count it as a gain',
    async () => {
      await open('2025-06-02');
      await expect(mine).toContainText(/You put in ₪[\d,.]+, not counted as a gain/);
      expect(Math.abs(amount(await mine.textContent()))).toBeLessThan(5_000);
    },
  );

  await demoStep(
    page,
    '2168',
    'A Saturday opens with what it has; the arrows go to the nearest days with a session',
    async () => {
      await open('2025-06-07');
      await expect(day.getByRole('group', { name: 'The market' })).toContainText(
        'New York was closed, Tel Aviv was closed.',
      );
      await day.getByRole('button', { name: 'Previous day' }).click();
      await expect(day.getByRole('heading', { name: 'Fri 06/06/2025' })).toBeVisible();
      await page.goBack();
      await expect(day.getByRole('heading', { name: 'Sat 07/06/2025' })).toBeVisible();
      await day.getByRole('button', { name: 'Next day' }).click();
      await expect(day.getByRole('heading', { name: 'Sun 08/06/2025' })).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2169',
    'The largest moves of that day, and a click opens the chart at that day',
    async () => {
      await open('2026-01-07');
      const market = day.getByRole('group', { name: 'The market' });
      await expect(market).toContainText('Of the symbols in your watchlists today, 6 of 6 have');
      await market.getByRole('button', { name: /^NVDA/ }).click();
      await expect(page).toHaveURL(/#\/chart/);
      await expect(page.getByRole('button', { name: /^Symbol: NVDA|^NVDA/ }).first()).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2170',
    'A note written on the day’s page is the Journal’s note of that day',
    async () => {
      await open('2026-01-07');
      await day.getByRole('textbox', { name: 'Note of 07/01/2026' }).fill('Sold too early');
      await day.getByRole('button', { name: 'Save note' }).click();
      const kept = async () =>
        JSON.stringify(await (await page.request.get('/api/journal/days')).json());
      await expect.poll(kept).toContain('Sold too early');
      await day.getByRole('textbox', { name: 'Note of 07/01/2026' }).fill('');
      await day.getByRole('button', { name: 'Save note' }).click();
      await expect.poll(kept).not.toContain('Sold too early');
    },
  );

  await demoStep(
    page,
    '2171',
    'Today opens the last session’s page, and the Calendar the page of a day that was',
    async () => {
      await page.goto('/#/today');
      await page.getByRole('button', { name: /^Last session: / }).click();
      await expect(page).toHaveURL(/#\/day\/\d{4}-\d\d-\d\d$/);
      await expect(mine).toBeVisible();
      await page.goto('/#/calendar');
      await page.getByRole('button', { name: 'Previous month' }).click();
      const calendar = page.getByRole('region', { name: 'Calendar', exact: true });
      await calendar
        .getByRole('button', { name: /^Open the page of/ })
        .first()
        .click();
      await expect(page).toHaveURL(/#\/day\/\d{4}-\d\d-\d\d$/);
    },
  );
  await clearLedger(page);
});

test('the page of a symbol (WV7)', async ({ page }) => {
  await freshStart(page);
  await seedDecisions(page);
  // The same symbol in a second account.
  const made = await page.request.post('/api/ledger/accounts', {
    data: { name: 'Old broker', currency: 'USD', kind: 'brokerage' },
  });
  const second = ((await made.json()) as { id: number }).id;
  const add = async (row: object) => {
    const saved = await page.request.post('/api/ledger/transactions', { data: row });
    expect(saved.ok()).toBe(true);
  };
  await add({ account_id: second, kind: 'opening_lot', currency: 'USD', symbol: 'AAPL', units: 10, amount: 150, day: '2022-05-02' }); // prettier-ignore

  const symbol = page.getByRole('region', { name: 'Symbol', exact: true });
  const part = (name: string | RegExp) => symbol.getByRole('group', { name });
  /** A table's rows as {column: text}, by the names the columns have on the screen. */
  const rowsOf = async (table: Locator) => {
    const columns = await table.locator('thead tr').last().locator('th, td').allTextContents();
    const rows = await table.locator('tbody tr').all();
    return Promise.all(
      rows.map(async (row) => {
        const cells = await row.locator('th, td').allTextContents();
        return Object.fromEntries(columns.map((c, i) => [c.trim(), (cells[i] ?? '').trim()]));
      }),
    );
  };

  await demoStep(
    page,
    '2181',
    'A right click on a symbol of the watchlist, Open its page: its price, its next event and a chart with your cost',
    async () => {
      const row = page.getByRole('region', { name: 'Watchlist' }).locator('[data-symbol="AAPL"]');
      await row.click({ button: 'right' });
      await page.getByRole('menuitem', { name: 'Open its page' }).click();
      await expect(page).toHaveURL(/#\/symbol\/AAPL$/);
      const top = part(/^AAPL · Apple/);
      await expect(top).toContainText('Next: ');
      await expect(top).toContainText('Cost: your average cost, over all your accounts');
      await top.getByRole('radio', { name: '6M' }).check();
      await expect(top.getByRole('button', { name: 'Open AAPL on the chart' })).toBeVisible();
      // Every part was read by the server that is there, not by a stub.
      await expect(part('Headlines').getByRole('link').first()).toBeVisible();
      await expect(symbol.getByText(/^Reading/)).toHaveCount(0);
      await expect(symbol.getByRole('alert')).toHaveCount(0);
    },
  );

  await demoStep(
    page,
    '2182',
    'What you hold, an account a row, with the same numbers as Portfolio › Holdings',
    async () => {
      const held = symbol.getByRole('table', { name: 'What you hold' });
      await expect(held.locator('tbody tr')).toHaveCount(2);
      await expect(held.locator('tbody tr').first()).toContainText('%');
      const here = await rowsOf(held);
      await part('What you hold').getByRole('button', { name: 'Open the portfolio' }).click();
      const holdings = page.getByRole('table', { name: 'Holdings' });
      await expect(holdings.getByRole('row', { name: /^AAPL/ })).toHaveCount(2);
      const there = (await rowsOf(holdings)).filter(
        (r) => r['Symbol']?.startsWith('AAPL') === true,
      );
      const shared = (await holdings.locator('thead th').allTextContents()).map((c) => c.trim());
      for (const row of here) {
        const same = there.find((r) => r['Account'] === row['Account']);
        expect(same).toBeDefined();
        for (const [column, text] of Object.entries(row))
          if (shared.includes(column)) expect(same?.[column], column).toBe(text);
      }
      expect(Object.keys(here[0] ?? {}).filter((c) => shared.includes(c)).length).toBeGreaterThan(
        3,
      );
      await page.goBack();
      await expect(held).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2183',
    'What you did: every transaction and decision, the newest first; one opens the page of its day',
    async () => {
      // A spec before this one may have written a decision on AAPL: only transactions are asserted.
      const did = part(/^What you did · \d+$/).getByRole('listitem');
      const newest = did.filter({ hasNotText: 'Decision' }).first();
      await expect(newest).toContainText('07/04/2025');
      await newest.getByRole('button').click();
      await expect(page).toHaveURL(/#\/day\/2025-04-07$/);
      await page.goBack();
      await expect(page).toHaveURL(/#\/symbol\/AAPL$/);
    },
  );

  await demoStep(page, '2184', 'A thesis written on the page is the Portfolio’s own', async () => {
    await part('Thesis')
      .getByRole('button', { name: /^Write/ })
      .click();
    const dialog = page.getByRole('dialog', { name: 'Thesis of AAPL' });
    await dialog.getByRole('textbox').first().fill('Sells more services every year');
    await dialog.getByRole('button', { name: /^(Save|Write)/ }).click();
    await expect(part('Thesis')).toContainText('Sells more services every year');
    await part('What you hold').getByRole('button', { name: 'Open the portfolio' }).click();
    await expect(
      page.getByRole('table', { name: 'Theses' }).getByRole('row', { name: /^AAPL/ }),
    ).toContainText('Sells more services every year');
    await page.request.delete('/api/ledger/theses/AAPL');
  });

  await demoStep(
    page,
    '2185',
    'A symbol sold in full says what it made, as the line of Portfolio › Decisions',
    async () => {
      const accounts = (await (await page.request.get('/api/ledger/accounts')).json()) as {
        id: number;
        name: string;
      }[];
      const main = accounts.find((a) => a.name === 'Main')?.id;
      await add({ account_id: main, kind: 'sell', currency: 'USD', symbol: 'MSFT', units: 60, price: 505.12, fee: 9, day: '2025-09-02' }); // prettier-ignore
      await page.goto('/#/symbol/MSFT');
      await reload(page);
      const line = symbol.getByRole('table', { name: 'What it made' });
      await expect(line).toBeVisible();
      const [here] = await rowsOf(line);
      await page.goto('/#/portfolio/decisions');
      const profit = page.getByRole('table', { name: 'What made the profit' });
      await expect(profit).toBeVisible();
      const there = (await rowsOf(profit)).find((r) => r['From'] === 'MSFT');
      for (const column of ['Price', 'Dollar', 'Dividends after tax', 'Costs', 'Total'])
        expect(here?.[column], column).toBe(there?.[column]);
    },
  );

  await demoStep(
    page,
    '2186',
    'The arrows go over the open watchlist, Change symbol picks any other, and Back returns',
    async () => {
      await page.goto('/#/symbol/AAPL');
      const next = symbol.getByRole('button', { name: 'Next symbol' });
      await expect(part(/^AAPL · /)).toBeVisible();
      await next.click();
      await expect(page).not.toHaveURL(/AAPL$/);
      await page.goBack();
      await expect(page).toHaveURL(/#\/symbol\/AAPL$/);
      await symbol.getByRole('button', { name: 'Change symbol' }).click();
      const search = page.getByRole('dialog', { name: 'Open the page of a symbol' });
      await search.getByRole('combobox').fill('SPX');
      await page.keyboard.press('Enter');
      await expect(page).toHaveURL(/#\/symbol\/%5EGSPC$/);
      await expect(symbol).toContainText('Not held.');
      await page.goBack();
      await expect(page).toHaveURL(/#\/symbol\/AAPL$/);
      await expect(part('What you hold')).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2187',
    'In a bar replay the page of its symbol waits until the replay ends; another symbol’s opens',
    async () => {
      await symbol.getByRole('button', { name: 'Open AAPL on the chart' }).click();
      await page.getByRole('button', { name: 'Replay', exact: true }).click();
      const bar = page.getByRole('toolbar', { name: 'Bar replay' });
      await expect(bar).toBeVisible();
      const entry = () => page.evaluate(() => (history.state as { key: number } | null)?.key);
      const before = await entry();
      await page.keyboard.press('Control+k');
      await page.keyboard.type('aapl its page');
      await expect(page.getByRole('option', { name: /^AAPL · its page/ })).toContainText(
        'after the replay',
      );
      await page.keyboard.press('Escape');
      await expect.poll(entry).toBe(before); // the palette's own entry is out of the history
      await page.goto('/#/symbol/AAPL');
      await expect(symbol).toContainText('A bar replay of AAPL is on');
      await expect(part('What you hold')).toHaveCount(0);
      await page.goto('/#/symbol/MSFT');
      await expect(part('What you hold')).toBeVisible();
      await page.goto('/#/chart');
      await bar.getByRole('button', { name: 'Exit replay' }).click();
      await page.goto('/#/symbol/AAPL');
      await expect(part('What you hold')).toBeVisible();
    },
  );
  await clearLedger(page);
});

test('where a number comes from (WV8)', async ({ page }) => {
  await freshStart(page);
  await seedDecisions(page);
  await page.goto('/#/portfolio/holdings');
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  const box = page.getByRole('dialog', { name: /^Where .* comes from$/ });
  const result = box.locator('[data-result]');
  const part = (name: string | RegExp) => box.getByRole('button', { name });
  const alt = { modifiers: ['Alt'] as 'Alt'[] };
  const value = portfolio.locator('[data-explained]').first();
  await expect(value).toBeVisible();
  /** "₪1,234.56" as 1234.56. */
  const number = (text: string | null) =>
    Number((text ?? '').replace('−', '-').replace(/[^\d.-]/g, ''));

  await demoStep(
    page,
    '2191',
    'Alt+click on a number: a window beside it says where it comes from; the page itself does not change',
    async () => {
      await page.keyboard.down('Alt');
      await expect(value).toHaveCSS('cursor', 'help');
      await expect(value).toHaveCSS('text-decoration-line', 'none');
      await page.keyboard.up('Alt');
      const text = (await value.textContent()) ?? '';
      await value.click(alt);
      await expect(result).toHaveText(text);
    },
  );

  await demoStep(
    page,
    '2192',
    'Its rows make it: the largest five, one line for the rest, and Show all',
    async () => {
      const rows = box.getByRole('listitem');
      const total = async () => {
        const cells = await rows.locator('> :first-child > :last-child').allTextContents();
        return cells.reduce((sum, c) => sum + number(c), 0);
      };
      const shown = number(await result.textContent());
      expect(Math.abs((await total()) - shown)).toBeLessThan(0.05);
      const all = box.getByRole('button', { name: /^Show all \d+$/ });
      if ((await all.count()) > 0) {
        await expect(rows).toHaveCount(6);
        await all.click();
        expect(Math.abs((await total()) - shown)).toBeLessThan(0.1);
      }
    },
  );

  await demoStep(
    page,
    '2193',
    'A step at a time to the source: an account, a holding, its units, and the transaction, which opens its day',
    async () => {
      await part(/^Main/).click();
      await part(/^AAPL/).click();
      await expect(box.getByText('= Units × Close × Dollar rate')).toBeVisible();
      await expect(box.getByText(/^Bank of Israel, /)).toBeVisible();
      await part(/^Units/).click();
      await expect(box.getByText(/^Your ledger, /).first()).toBeVisible();
      await box.getByRole('button', { name: 'Back' }).click();
      await part(/^Units/).click();
      await box
        .getByRole('button', { name: /^Open the page of / })
        .first()
        .click();
      await expect(page).toHaveURL(/#\/day\/\d{4}-\d\d-\d\d$/);
      await expect(box).toHaveCount(0);
      await page.goBack();
      await expect(value).toBeVisible();
    },
  );

  await demoStep(
    page,
    '2194',
    'Net worth: the tax if all were sold today, by the law’s steps, with a way to its setting',
    async () => {
      await page.goto('/#/portfolio/net-worth');
      const row = portfolio.getByRole('row', { name: /tax/i }).filter({ hasText: '₪' }).first();
      const tax = row.locator('[data-explained]').first();
      const text = (await tax.textContent()) ?? '';
      await tax.click(alt);
      await expect(result).toHaveText(text);
      await expect(box.getByRole('listitem').first()).toBeVisible();
      await page.keyboard.press('Escape');
      const after = portfolio
        .getByRole('row', { name: /If all were sold today/ })
        .locator('[data-explained]');
      const sum = (await after.textContent()) ?? '';
      await after.click(alt);
      await expect(result).toHaveText(sum);
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '2195',
    'Hidden amounts are hidden in the window too, and Copy is off',
    async () => {
      await page.goto('/#/portfolio/holdings');
      await page.keyboard.press('Alt+Shift+m');
      await value.click(alt);
      await expect(result).toContainText('••••');
      await expect(box.getByRole('button', { name: 'Copy' })).toBeDisabled();
      await page.keyboard.press('Escape');
      await page.keyboard.press('Alt+Shift+m');
    },
  );

  await demoStep(
    page,
    '2196',
    'Alt+W: every such number is a button for Tab and Enter; here a price of the watchlist',
    async () => {
      await page.goto('/#/chart');
      await page.keyboard.press('Alt+w');
      await expect(page.getByRole('status').filter({ hasText: 'Explain mode' })).toBeVisible();
      const change = page
        .getByRole('region', { name: 'Watchlist' })
        .locator('[data-symbol="MSFT"] [data-explained]')
        .nth(1);
      await change.focus();
      const text = (await change.textContent()) ?? '';
      await page.keyboard.press('Enter');
      await expect(result).toHaveText(text);
      await expect(box.getByText('= Last close − The close before it')).toBeVisible();
      await page.keyboard.press('Escape');
      await page.keyboard.press('Escape');
      await expect(change).not.toHaveAttribute('role', 'button');
    },
  );

  await demoStep(
    page,
    '2202',
    'The page of a day: its result opens too, and the money put in on the day is taken off it',
    async () => {
      await page.goto('/#/day/2025-06-02');
      const made = page
        .getByRole('group', { name: 'Your portfolio', exact: true })
        .locator('[data-explained]')
        .first();
      const text = (await made.textContent()) ?? '';
      await made.click(alt);
      await expect(result).toHaveText(text);
      await expect(
        box.getByText('= Worth at its end − Worth the day before − Money in'),
      ).toBeVisible();
      await page.keyboard.press('Escape');
    },
  );
  await clearLedger(page);
});
