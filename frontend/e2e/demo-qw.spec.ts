import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { clearDrawings, clearLedger, freshStart, openTab } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/**
 * Phase QW's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos QW` records it. QW1 (ADR 0248) and QW2 (ADR 0249): 1991 to 2001;
 * QW3 (ADR 0251): 2016 to 2020; QW4 (ADR 0253): 2023 to 2027; QW5 (ADR 0254): 2032 to 2036;
 * QW6 (ADR 0257): 2064 to 2068.
 */

test.afterEach(saveDemo);

test('gains and losses in two colours of your own', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  const settings = page.getByRole('dialog', { name: 'Settings' });
  const [blue, orange] = ['rgb(88, 166, 255)', 'rgb(255, 166, 87)'];

  await demoStep(
    page,
    '1991',
    'Settings › Appearance: My colors, a colour for gains and one for losses, with a preview',
    async () => {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      await settings.getByRole('tab', { name: 'Appearance' }).click();
      await settings.getByLabel('Gain and loss colors').selectOption('my_colors');
      await settings.getByLabel('Gains', { exact: true }).fill('#58a6ff');
      await settings.getByLabel('Losses', { exact: true }).fill('#ffa657');
      await expect(settings.getByText('+1.23%')).toHaveCSS('color', blue);
      await expect(settings.getByText('−1.23%')).toHaveCSS('color', orange);
    },
  );

  await demoStep(
    page,
    '1992',
    'A colour too dark for the theme is lightened until it reads: navy is shown as a light blue',
    async () => {
      await settings.getByLabel('Gains', { exact: true }).fill('#000080');
      const shown = settings.getByText('+1.23%');
      await expect(shown).not.toHaveCSS('color', blue);
      await expect(shown).not.toHaveCSS('color', 'rgb(0, 0, 128)');
      await settings.getByLabel('Gains', { exact: true }).fill('#58a6ff');
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '1993',
    'The watchlist and Markets take the pair; the candles stay green and red',
    async () => {
      await page.getByRole('button', { name: 'Markets', exact: true }).click();
      const movers = page.getByRole('region', { name: 'Movers' });
      await movers.getByRole('radio', { name: 'Down' }).check();
      await expect(movers.locator('td[class*="_down_"]').first()).toHaveCSS('color', orange);
      const candle = await page.evaluate(() =>
        getComputedStyle(document.documentElement).getPropertyValue('--color-up').trim(),
      );
      expect(candle).toBe('#089981');
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
    },
  );

  await demoStep(
    page,
    '1994',
    'Portfolio: gains in shekels are coloured, a value, a weight and a tax are not',
    async () => {
      await openTab(page, 'Portfolio');
      const holdings = page
        .getByRole('region', { name: 'Portfolio', exact: true })
        .getByRole('table', { name: 'Holdings' });
      const row = holdings.getByRole('row').filter({ hasText: 'AAPL' });
      // The day, the gain and its percent (QW4).
      await expect(row.locator('[data-dir]')).toHaveCount(3);
      await expect(row.locator('[data-dir="down"]').last()).toHaveCSS('color', orange);
    },
  );
  await clearLedger(page);
});

test('the frame holds: a silent server, the bar, the alert and the Desk', async ({ page }) => {
  await clearDrawings(page); // no plan yet
  await freshStart(page);
  await seedLedger(page);
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  const note = page.getByRole('alert').filter({ hasText: "ChartLab's server does not answer." });

  await demoStep(
    page,
    '1995',
    'The server stops: a note says so and from when the screen is; the holdings stay in place',
    async () => {
      await openTab(page, 'Portfolio');
      await expect(portfolio.getByRole('table', { name: 'Holdings' })).toContainText('AAPL');
      await page.route('**/api/**', (route) => route.abort());
      await expect(note).toBeVisible({ timeout: 15_000 });
      await expect(note).toContainText('What is on the screen is from before');
      await expect(portfolio.getByRole('table', { name: 'Holdings' })).toContainText('AAPL');
    },
  );

  await demoStep(page, '1996', 'It is back: the note goes away by itself', async () => {
    await page.unroute('**/api/**');
    await expect(note).toHaveCount(0, { timeout: 10_000 });
    await page.getByRole('button', { name: 'Chart', exact: true }).click();
  });
  await clearLedger(page);

  await demoStep(
    page,
    '1997',
    'Create alert: what is wrong is written beside its field, and the date is DD/MM/YYYY',
    async () => {
      await page.keyboard.press('Alt+a');
      const form = page.getByRole('dialog', { name: 'Create alert on AAPL' });
      await expect(
        form.getByRole('textbox', { name: 'Only on (exchange date, optional)' }),
      ).toHaveAttribute('placeholder', 'DD/MM/YYYY');
      await form.getByLabel('Level').fill('');
      await form.getByRole('button', { name: 'Create alert' }).click();
      await expect(form.getByLabel('Level')).toBeFocused();
      await expect(form.getByLabel('Level')).toHaveAccessibleDescription('Enter a number.');
      await page.keyboard.press('Escape');
    },
  );

  await demoStep(
    page,
    '1998',
    'The Alerts panel, still empty, has one Create alert button',
    async () => {
      await openTab(page, 'Alerts');
      await expect(
        page
          .getByRole('tabpanel', { name: 'Alerts' })
          .getByRole('button', { name: 'Create alert', exact: true }),
      ).toHaveCount(1);
    },
  );

  await demoStep(
    page,
    '1999',
    'The Desk: only Exits asks for the plan; the steps after it wait for the plan, in grey',
    async () => {
      await openTab(page, 'Desk');
      const desk = page.getByRole('list', { name: 'Desk steps' });
      await expect(desk.getByText('Waits for the plan').first()).toBeVisible();
      await expect(desk.getByText('Draw the plan first')).toHaveCount(1);
    },
  );

  await demoStep(
    page,
    '2000',
    'The Screener: every number on the right, under its header, and the change coloured',
    async () => {
      await openTab(page, 'Screener');
      const screener = page.getByRole('region', { name: 'Screener', exact: true });
      await screener.getByRole('button', { name: 'Run screen' }).click();
      const cell = screener.getByRole('row').filter({ hasText: 'NVDA' }).getByRole('cell').last();
      await expect(cell).toHaveCSS('text-align', 'right');
      await expect(screener.getByRole('columnheader', { name: 'Price' })).toHaveCSS(
        'text-align',
        'right',
      );
    },
  );

  await demoStep(
    page,
    '2001',
    'At 1440 px every button of the top bar is inside the window',
    async () => {
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
      await page.setViewportSize({ width: 1440, height: 900 });
      const box = await page.getByRole('button', { name: 'Take a snapshot' }).boundingBox();
      expect((box?.x ?? 1440) + (box?.width ?? 0)).toBeLessThanOrEqual(1440);
    },
  );
});

test('alerts on the chart', async ({ page }) => {
  await clearDrawings(page);
  const alerts = async () =>
    (
      (await (await page.request.get('/api/alerts')).json()) as {
        alerts: { id: string; active: boolean; rule: { level: number } }[];
      }
    ).alerts;
  for (const a of await alerts()) await page.request.delete(`/api/alerts/${a.id}`);
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  const chart = page.getByTestId('chart-canvas');
  const menu = async (name: RegExp) => {
    await chart.click({ button: 'right', position: { x: 300, y: 150 } });
    return page.getByRole('menuitem', { name });
  };
  const status = (text: string) => page.getByRole('status').filter({ hasText: text });
  const drag = async (dy: number) => {
    const box = await chart.boundingBox();
    if (box === null) throw new Error('no chart');
    await page.mouse.move(box.x + 300, box.y + 150);
    await page.mouse.down();
    await page.mouse.move(box.x + 300, box.y + 150 + dy, { steps: 10 });
  };
  let level: number | undefined;

  await demoStep(
    page,
    '2016',
    'A right click on the chart: Create alert at that price, the form opens with the level in it',
    async () => {
      await (await menu(/^Create alert at/)).click();
      const form = page.getByRole('dialog', { name: 'Create alert on AAPL' });
      await expect(form.getByLabel('Level')).not.toHaveValue('');
      await form.getByRole('button', { name: 'Create alert' }).click();
      await expect(status('Created alert')).toBeVisible();
      level = (await alerts())[0]?.rule.level;
    },
  );

  await demoStep(
    page,
    '2017',
    'Its line, dashed with a bell, is dragged to a new level; Undo puts it back',
    async () => {
      await drag(60);
      await page.mouse.up();
      await expect(status('Moved alert')).toBeVisible();
      expect((await alerts())[0]?.rule.level).toBeLessThan(level ?? 0);
      await status('Moved alert').getByRole('button', { name: 'Undo' }).click();
      await expect.poll(async () => (await alerts())[0]?.rule.level).toBe(level);
    },
  );

  await demoStep(page, '2018', 'Esc in the middle of a drag changes nothing', async () => {
    await drag(60);
    await page.keyboard.press('Escape');
    await page.mouse.up();
    expect((await alerts())[0]?.rule.level).toBe(level);
  });

  await demoStep(
    page,
    '2019',
    'A right click on the line edits, pauses or deletes the alert; Pause takes the line away',
    async () => {
      await (await menu(/^Edit alert at/)).click();
      const form = page.getByRole('dialog', { name: 'Edit alert on AAPL' });
      await form.getByLabel('Condition').selectOption('Crossing up');
      await form.getByRole('button', { name: 'Save alert' }).click();
      await expect(status('Changed alert: AAPL crossing up')).toBeVisible();
      await (await menu(/^Pause alert at/)).click();
      await expect(status('Paused alert')).toBeVisible();
      expect((await alerts())[0]?.active).toBe(false);
      await status('Paused alert').getByRole('button', { name: 'Undo' }).click();
      await expect.poll(async () => (await alerts())[0]?.active).toBe(true);
    },
  );

  await demoStep(page, '2020', 'In Bar Replay the lines are hidden', async () => {
    await page.getByRole('button', { name: 'Replay', exact: true }).click();
    const bar = page.getByRole('toolbar', { name: 'Bar replay' });
    await bar.getByRole('button', { name: 'Start at a random bar' }).click();
    await expect(await menu(/^Reset chart view/)).toBeVisible();
    await expect(page.getByRole('menuitem', { name: /alert at/ })).toHaveCount(0);
    await page.keyboard.press('Escape');
    await bar.getByRole('button', { name: 'Exit replay' }).click();
  });
  for (const a of await alerts()) await page.request.delete(`/api/alerts/${a.id}`);
});

test('the portfolio’s face', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  await page.request.post('/api/ledger/accounts', {
    data: { name: 'Savings', currency: 'ILS', kind: 'cash' },
  });
  await page.goto('/');
  const region = page.getByRole('region', { name: 'Portfolio', exact: true });
  const headline = region.getByRole('region', { name: 'Portfolio value' });
  const table = region.getByRole('table', { name: 'Holdings' });
  const account = region.getByRole('combobox', { name: 'Account' });

  try {
    await demoStep(
      page,
      '2023',
      'Portfolio opens with its value, the last session’s change and both gains, and the closes’ date',
      async () => {
        await openTab(page, 'Portfolio');
        for (const name of [
          'Value',
          'Day’s change',
          'Gain since the start',
          'Gain on what is held',
        ])
          await expect(headline.getByText(name, { exact: true }).locator('..')).toHaveText(/₪\d/);
        await expect(headline).toContainText('All accounts');
        await expect(headline.getByText(/^Prices of \d\d\/\d\d\/\d{4}\.$/)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '2024',
      'Holdings: a click on Weight sorts, the last row adds up, and the menu adds a column',
      async () => {
        await table.getByRole('button', { name: 'Weight', exact: true }).click();
        const sorted = table.getByRole('columnheader', { name: /^Weight/ });
        const first = await sorted.getAttribute('aria-sort');
        expect(first).toMatch(/^(as|des)cending$/);
        await expect(table.getByRole('row').last()).toContainText('Total');
        await region.getByRole('button', { name: 'Holdings columns' }).click();
        await page.getByRole('menuitemcheckbox', { name: 'Tax if sold (₪)' }).click();
        await page.keyboard.press('Escape');
        await expect(table.getByRole('columnheader', { name: 'Tax if sold (₪)' })).toBeVisible();
        await page.reload(); // both are kept
        await expect(table.getByRole('columnheader', { name: 'Tax if sold (₪)' })).toBeVisible();
        await expect(sorted).toHaveAttribute('aria-sort', first ?? '');
      },
    );

    await demoStep(
      page,
      '2025',
      'Pick an account: the headline is its own; Allocation is always of every account',
      async () => {
        await account.selectOption({ label: 'Savings (Cash, ILS)' });
        await expect(headline).toContainText('Savings');
        await expect(region.getByText('Nothing is held here:')).toBeVisible();
        await region.getByRole('tab', { name: 'Allocation' }).click();
        await expect(headline).toContainText('All accounts');
        await expect(account).toHaveCount(0);
      },
    );

    await demoStep(
      page,
      '2026',
      'Each tab has an address: Back returns to the one before',
      async () => {
        await expect(page).toHaveURL(/#\/portfolio\/allocation$/);
        await page.goBack();
        await expect(region.getByRole('tab', { name: 'Holdings' })).toHaveAttribute(
          'aria-selected',
          'true',
        );
        await account.selectOption({ index: 0 });
      },
    );

    await demoStep(page, '2027', 'Ledger health is one line, and a click opens it', async () => {
      const line = region.getByText(/^Ledger health: \d+ things? to fix$/);
      const fix = region.getByRole('button', { name: 'Type a price: NOBARS.TA' });
      await expect(fix).toBeHidden();
      await line.click();
      await expect(fix).toBeVisible();
    });
  } finally {
    await clearLedger(page);
  }
});

test('the portfolio seen, and private', async ({ page }) => {
  await freshStart(page);
  await seedLedger(page);
  const region = page.getByRole('region', { name: 'Portfolio', exact: true });
  const table = region.getByRole('table', { name: 'Holdings' });
  const total = table.getByRole('row', { name: /^Total/ });
  const mark = page.getByRole('button', { name: 'Hide amounts', exact: true });
  try {
    await openTab(page, 'Portfolio');

    await demoStep(
      page,
      '2032',
      'The eye in the top bar (Alt+Shift+M): every amount and unit is ••••, the percents and prices stay',
      async () => {
        await expect(total).toContainText(/₪\d/);
        await mark.click();
        await expect(total).toContainText('••••');
        await expect(total).not.toContainText(/₪\d/);
        await expect(total).toContainText(/\d%/);
        await page.reload(); // kept until it is turned off
        await expect(mark).toHaveAttribute('aria-pressed', 'true');
        await expect(total).toContainText('••••');
      },
    );

    await demoStep(
      page,
      '2033',
      'A field with an amount shows it only while you type in it',
      async () => {
        await region.getByRole('button', { name: 'Add transaction' }).click();
        const dialog = page.getByRole('dialog', { name: 'Add transaction' });
        const units = dialog.getByRole('spinbutton', { name: 'Units', exact: true });
        await units.fill('120');
        await expect(units).not.toHaveCSS('color', 'rgba(0, 0, 0, 0)');
        await dialog.getByRole('textbox', { name: 'Note' }).click();
        await expect(units).toHaveCSS('color', 'rgba(0, 0, 0, 0)');
        await page.keyboard.press('Escape');
        await expect(dialog).toBeHidden();
        await page.keyboard.press('Alt+Shift+M');
        await expect(total).toContainText(/₪\d/);
      },
    );

    await demoStep(
      page,
      '2034',
      'Holdings as a map: a square a holding by its value, the cash too, coloured by the day or the gain',
      async () => {
        await region.getByRole('radio', { name: 'Map' }).click();
        const map = region.getByRole('group', { name: /^Holdings by value/ });
        await expect(map.getByRole('button', { name: /^AAPL/ })).toBeVisible();
        await expect(map.getByRole('img', { name: /^Cash/ })).toBeVisible();
        await region.getByRole('radio', { name: 'Gain' }).click();
        await expect(map.getByRole('button', { name: /^AAPL −/ })).toHaveAttribute(
          'title',
          /; gain −₪/,
        );
        await map.getByRole('button', { name: /^AAPL/ }).click();
        await expect(page.getByLabel('Price legend')).toContainText('Apple Inc.');
      },
    );

    await demoStep(
      page,
      '2035',
      'Allocation: each weight is a bar, with a mark at its target',
      async () => {
        await page.request.put('/api/ledger/targets/holding', {
          data: { weights: { AAPL: 40, 'TEVA.TA': 30, Cash: 30 }, active: true },
        });
        await openTab(page, 'Portfolio');
        await region.getByRole('tab', { name: 'Allocation' }).click();
        const row = region
          .getByRole('table', { name: 'Allocation by holding' })
          .getByRole('row', { name: /^TEVA/ });
        await expect(row.getByTitle(/%, the target 30\.00% at the mark$/)).toBeVisible();
      },
    );

    await demoStep(
      page,
      '2036',
      'Today opens the portfolio’s card with the last session: its change, and what moved it most',
      async () => {
        await page.getByRole('button', { name: 'More pages' }).click();
        await page.getByRole('menuitemradio', { name: 'Today' }).click();
        const line = page.getByRole('button', { name: /moved it most/ });
        await expect(line).toHaveText(
          /^\d\d\/\d\d\/\d{4}: [+−]?₪[\d.,]+ \([+−]?[\d.]+%\), \S+ moved it most: /,
        );
        await line.click();
        await expect(region).toBeVisible();
      },
    );
  } finally {
    await clearLedger(page);
  }
});

test('a symbol at a glance, the market on every page, and the interval typed', async ({ page }) => {
  await freshStart(page);
  await page.request.put('/api/symbol-notes/NVDA', { data: { note: 'Trim above $900' } });
  await page.goto('/');
  const row = page.locator('tr[data-symbol="NVDA"]');
  const card = page.getByRole('region', { name: 'Quick look: NVDA' });
  await expect(row).toContainText('%');
  await page.waitForLoadState('networkidle');

  await demoStep(
    page,
    '2064',
    'Rest the mouse on a row: its price, three months, the next event and your note',
    async () => {
      await row.hover();
      await expect(card).toContainText('NVIDIA Corporation');
      await expect(card.locator('polyline')).toBeVisible();
      await expect(card).toContainText('Trim above $900');
    },
  );

  await demoStep(page, '2065', 'Alt+Q opens it on the focused row, and Esc closes it', async () => {
    await page.mouse.move(400, 400);
    await expect(card).toHaveCount(0);
    await row.focus();
    await page.keyboard.press('Alt+q');
    await expect(card).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(card).toHaveCount(0);
  });

  await demoStep(
    page,
    '2066',
    'A comma, 60 and Enter: the chart is on 1h; 7 is said not to exist',
    async () => {
      await page.keyboard.press(',');
      const field = page.getByRole('textbox', { name: 'Interval of the chart' });
      await field.fill('7');
      await page.keyboard.press('Enter');
      await expect(page.getByRole('alert')).toHaveText('There is no “7” interval.');
      await field.fill('60');
      await page.keyboard.press('Enter');
      await expect(page.getByLabel('Price legend')).toContainText('1h');
    },
  );

  const strip = page.getByRole('list', { name: 'Market strip' }).getByRole('button');
  await demoStep(
    page,
    '2067',
    'The pages’ top bar has the market strip: SPX and BTC, with the day’s change',
    async () => {
      await page.getByRole('button', { name: 'Markets', exact: true }).click();
      await expect(strip).toHaveText([/^SPX .*%$/, /^BTC .*%$/]);
    },
  );

  await demoStep(
    page,
    '2068',
    'Settings › General: a symbol of your own on the strip; a click charts it',
    async () => {
      await page.getByRole('button', { name: 'Settings', exact: true }).click();
      const settings = page.getByRole('dialog', { name: 'Settings' });
      await settings.getByRole('tab', { name: 'General' }).click();
      await settings.getByLabel('Symbol 3').fill('MSFT');
      await page.keyboard.press('Escape');
      await strip.filter({ hasText: 'MSFT' }).click();
      await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
    },
  );
  await page.request.delete('/api/symbol-notes/NVDA');
});
