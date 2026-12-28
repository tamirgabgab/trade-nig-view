import { expect, test, type Page } from '@playwright/test';

import { clearLedger, freshStart, openTab, reload } from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';

/** Phase QW (docs/QW_PLAN.md): the gains' and the losses' own colours (QW1, ADR 0248), and the
 *  frame that does not break (QW2, ADR 0249). */

test.beforeEach(async ({ page }) => {
  await freshStart(page);
});

/** A colour as the browser computes it: 'rgb(r, g, b)'. */
const rgb = (hex: string) =>
  `rgb(${[1, 3, 5].map((i) => String(parseInt(hex.slice(i, i + 2), 16))).join(', ')})`;

test('My colors: numbers, cards and tinted cells take the picked pair; the candles do not', async ({
  page,
}) => {
  await page.goto('/');
  // Both read well on the dark theme, so they are shown as they are.
  const [gain, loss] = ['#58a6ff', '#ffa657'];
  const token = (name: string) =>
    page.evaluate(
      (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim(),
      name,
    );
  const candles = [await token('--color-up'), await token('--color-down')];
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await dialog.getByRole('tab', { name: 'Appearance' }).click();
  await dialog.getByLabel('Gain and loss colors').selectOption('my_colors');
  await dialog.getByLabel('Gains', { exact: true }).fill(gain);
  await dialog.getByLabel('Losses', { exact: true }).fill(loss);
  await expect(dialog.getByText('+1.23%')).toHaveCSS('color', rgb(gain));
  await expect(dialog.getByText('−1.23%')).toHaveCSS('color', rgb(loss));
  await page.keyboard.press('Escape');
  expect([await token('--color-up'), await token('--color-down')]).toEqual(candles);

  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  const markets = page.getByRole('region', { name: 'Markets', exact: true });
  await markets.getByRole('group', { name: /members by/ }).waitFor();
  // Every number on the page that says which way it went is in one of the two.
  const colours = await markets
    .locator('[class*="_up_"], [class*="_down_"]')
    .evaluateAll((all) =>
      all.map((e) => [e.matches('[class*="_up_"]') ? 'up' : 'down', getComputedStyle(e).color]),
    );
  expect(colours.length).toBeGreaterThan(3);
  for (const [dir, colour] of colours) expect(colour).toBe(rgb(dir === 'up' ? gain : loss));
});

// The app's own CSS, as the build writes it (`#fff`, not `#ffffff`), and not tokens.css as text.
test('My colors read on every theme of the built app', async ({ page }) => {
  await page.goto('/');
  const read = await page.request.get('/api/settings');
  let { revision } = (await read.json()) as { revision: number };
  const { settings } = (await read.json()) as { settings: { appearance: object } };
  const themes = 'dark light midnight graphite amber paper contrast black'.split(' ');
  for (const theme of themes) {
    const saved = await page.request.put('/api/settings', {
      data: {
        revision,
        settings: {
          ...settings,
          appearance: {
            ...settings.appearance,
            theme,
            pnl: 'my_colors',
            gain_color: '#2f6fe4',
            loss_color: '#ffa657',
          },
        },
      },
    });
    expect(saved.ok(), await saved.text()).toBe(true);
    ({ revision } = (await saved.json()) as { revision: number });
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    await expect(page.locator('html')).toHaveAttribute('data-pnl', 'my_colors');
    // The least contrast of a gain and of a loss on a surface, and of the text on a full tint.
    const least = await page.evaluate(() => {
      const style = getComputedStyle(document.documentElement);
      const ink = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
      if (ink === null) throw new Error('no canvas');
      const light = (...layers: [string, number][]) => {
        for (const [token, share] of layers) {
          ink.globalAlpha = share;
          ink.fillStyle = style.getPropertyValue(token).trim();
          ink.fillRect(0, 0, 1, 1);
        }
        const [r = 0, g = 0, b = 0] = [...ink.getImageData(0, 0, 1, 1).data].map((v) => {
          const x = v / 255;
          return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
        });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;
      };
      const ratio = (a: number, b: number) => Math.max(a, b) / Math.min(a, b);
      const surfaces = ['--color-bg', '--color-surface', '--color-surface-raised'];
      return {
        text: Math.min(
          ...['--color-up-text', '--color-down-text'].flatMap((t) =>
            surfaces.map((s) => ratio(light([t, 1]), light([s, 1]))),
          ),
        ),
        fill: Math.min(
          ...['--color-gain-fill', '--color-loss-fill'].map((t) =>
            ratio(light(['--color-text', 1]), light(['--color-surface', 1], [t, 0.55])),
          ),
        ),
      };
    });
    expect(least.text, theme).toBeGreaterThanOrEqual(theme === 'contrast' ? 7 : 4.5);
    expect(least.fill, theme).toBeGreaterThanOrEqual(4.4); // a canvas rounds each layer
  }
});

// Said when the field is left, it must not move the button that the same click is on.
test('an alert’s error keeps the form where it was, so the click is not lost', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
  await page.keyboard.press('Alt+a');
  const form = page.getByRole('dialog', { name: 'Create alert on AAPL' });
  const send = form.getByRole('button', { name: 'Create alert' });
  for (const [watch, name] of [
    [null, 'Level'],
    ['Opening bell', 'Minutes after the open'],
  ] as const) {
    if (watch !== null) await form.getByLabel('Watch').selectOption({ label: watch });
    const field = form.getByLabel(name);
    await field.fill('');
    const before = await send.boundingBox();
    await field.press('Tab');
    await expect(field).toHaveAccessibleDescription(/^Enter /);
    const after = await send.boundingBox();
    expect(Math.abs((after?.y ?? 0) - (before?.y ?? 0)), name).toBeLessThan(4);
  }
  await form.getByRole('button', { name: 'Cancel' }).click();
  await expect(form).toBeHidden();
});

/** The widest any button of the top bar passes the next one's left edge, or the last the window's
 *  right edge, in px (0: none does). */
const overflow = (page: Page) =>
  page.evaluate(async () => {
    // Two frames: past a new width's media queries, and the render they start.
    for (let k = 0; k < 2; k++) await new Promise((done) => requestAnimationFrame(done));
    // Not a menu's rows: one that is closing keeps its place of before.
    const buttons = [
      ...document.querySelectorAll('[aria-label="App toolbar"] button:not([role^="menuitem"])'),
    ];
    const boxes = buttons.map((b) => b.getBoundingClientRect()).filter((box) => box.width > 0);
    return Math.max(
      0,
      ...boxes.map((box, i) => Math.round(box.right - (boxes[i + 1]?.left ?? window.innerWidth))),
    );
  });

test('no button of the top bar leaves the window or covers another, from 1280 to 1920: long layout name or not, a run or not', async ({
  page,
}) => {
  test.slow();
  let run = false; // a backfill at 42%: its chip is in the bar (WV2)
  await page.route('**/api/backfill', async (route) => {
    const body = (await (await route.fetch()).json()) as object;
    const running = {
      running: true,
      current: { symbol: 'AAPL', series: '5m' },
      done_days: 42,
      total_days: 100,
    };
    await route.fulfill({ json: run ? { ...body, ...running } : body });
  });
  await page.goto('/');
  const layout = page.getByRole('button', { name: /^Layout: / });
  await layout.waitFor();
  // Every 20 px, and each width where the bar changes with one pixel above it.
  const steps = [1279, 1280, 1439, 1440, 1499, 1500, 1559, 1560, 1679, 1680];
  const widths = Array.from({ length: 33 }, (_, i) => 1280 + 20 * i).concat(steps);
  const bad: string[] = [];
  const walk = async (what: string) => {
    for (const width of widths) {
      await page.setViewportSize({ width, height: 800 });
      const over = await overflow(page);
      if (over > 0) bad.push(`${what} at ${String(width)}: ${String(over)} px`);
    }
  };
  await walk('short');
  await layout.click();
  await page.getByRole('menuitem', { name: 'Rename…' }).click();
  const rename = page.getByRole('dialog');
  await rename.getByRole('textbox').fill('Swing trades on small caps, weekly review and more');
  await rename.getByRole('textbox').press('Enter');
  await expect(layout).toHaveAccessibleName(/^Layout: Swing trades/);
  await walk('long');
  run = true;
  await page.setViewportSize({ width: 1280, height: 800 });
  await reload(page);
  await expect(page.getByRole('button', { name: 'Backfill 42% done: show it' })).toBeVisible();
  await expect(layout).toHaveAccessibleName(/^Layout: Swing trades/);
  await walk('long, with a run');
  expect(bad).toEqual([]);
});

/** The page's cumulative layout shift, from its first paint (`watchShift` before it opens). */
const shift = (page: Page) => page.evaluate(() => (window as unknown as { shift: number }).shift);

/** The page's layout shift, added up from its first paint into `window.shift`. */
async function measureShift(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    const w = window as unknown as { shift: number };
    w.shift = 0;
    new PerformanceObserver((list) => {
      for (const e of list.getEntries() as (PerformanceEntry & { value: number })[])
        w.shift += e.value;
    }).observe({ type: 'layout-shift', buffered: true });
  });
}

for (const [name, path] of [
  ['Markets', '/#/markets'],
  ['Sectors › Map', '/#/sectors/map'],
] as const)
  test(`${name} holds its place while it loads: a layout shift under 0.1`, async ({ page }) => {
    await measureShift(page);
    await page.goto('about:blank'); // a hash alone would not load the page again
    await page.goto(path);
    await page.getByRole('group', { name: /members by/ }).waitFor();
    await page.waitForLoadState('networkidle');
    expect(await shift(page)).toBeLessThan(0.1);
  });

test('a server that does not answer: one note over every page, and it fills in by itself', async ({
  page,
}) => {
  await page.goto('/');
  await seedLedger(page);
  await page.reload();
  await page.getByRole('button', { name: /^Layout: / }).waitFor();
  const note = page.getByRole('alert').filter({ hasText: "ChartLab's server does not answer." });
  await expect(note).toHaveCount(0);

  await page.route('**/api/**', (route) => route.abort());
  await page.getByRole('button', { name: '1 week', exact: true }).click();
  await expect(page.getByRole('button', { name: /^Layout: .*, Not saved$/ })).toBeVisible();
  await expect(note).toBeVisible({ timeout: 15_000 }); // the next look at the server
  await expect(note).toContainText('What is on the screen is from before');
  await page.getByRole('button', { name: 'Markets', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Markets', exact: true })).toBeVisible();
  await expect(note).toHaveCount(1);
  await expect(page.getByText('Failed to fetch')).toHaveCount(0);
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await openTab(page, 'Portfolio');
  const portfolio = page.getByRole('region', { name: 'Portfolio', exact: true });
  await expect(portfolio.getByText('Reading your portfolio…')).toBeAttached();
  await expect(page.getByText('Failed to fetch')).toHaveCount(0);
  // An empty table, or "add an account", would say "you hold nothing".
  await expect(portfolio.getByRole('table', { name: 'Holdings' })).toHaveCount(0);
  await expect(portfolio).not.toContainText('add an account');

  await page.unroute('**/api/**');
  await note.getByRole('button', { name: 'Retry' }).click();
  await expect(note).toHaveCount(0);
  await expect(
    portfolio
      .getByRole('table', { name: 'Holdings' })
      .getByRole('button', { name: 'AAPL', exact: true }),
  ).toBeVisible();
  // The layout changed meanwhile is saved by itself.
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  await expect(page.getByRole('button', { name: /^Layout: .*, Saved$/ })).toBeVisible();
  await clearLedger(page);
});

test('no internet: the server is on this computer, so the pages read and save as before', async ({
  page,
}) => {
  // The browser says so once, when the network goes; localhost still answers.
  await page.evaluate(() => window.dispatchEvent(new Event('offline')));
  await page.goto('/#/today');
  const today = page.getByRole('region', { name: 'Today' });
  await expect(today.getByText(/^Since/)).toBeVisible();
  await page.goto('/#/portfolio');
  const region = page.getByRole('region', { name: 'Portfolio', exact: true });
  await region.getByRole('button', { name: 'Add account' }).first().click();
  const dialog = page.getByRole('dialog', { name: 'Add account' });
  await dialog.getByRole('textbox', { name: 'Name' }).fill('Offline');
  await dialog.getByRole('button', { name: 'Add account' }).click();
  await expect(dialog).toBeHidden();
  await expect(region.getByRole('combobox', { name: 'Account' })).toContainText('Offline');
  await clearLedger(page);

  // What the server could not download meanwhile is asked again when the internet is back.
  let down = true;
  await page.route('**/api/bars?*', (route) =>
    down
      ? route.fulfill({
          status: 502,
          contentType: 'application/problem+json',
          body: JSON.stringify({
            title: 'Provider',
            status: 502,
            detail: 'no internet',
            code: 'x',
          }),
        })
      : route.fallback(),
  );
  await page.goto('/#/chart');
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.type('MSFT');
  await page.keyboard.press('Enter');
  await expect(page.getByText('no internet').first()).toBeVisible({ timeout: 20_000 });
  down = false;
  await page.evaluate(() => {
    window.dispatchEvent(new Event('online'));
  });
  await expect(page.getByText('no internet')).toHaveCount(0);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('every tab of the portfolio holds its place while it loads: a layout shift under 0.1', async ({
  page,
}) => {
  test.setTimeout(90_000);
  await seedLedger(page);
  await measureShift(page);
  try {
    for (const tab of [
      'holdings',
      'performance',
      'decisions',
      'allocation',
      'risk',
      'stress',
      'income-tax',
      'net-worth',
      'goals',
    ]) {
      await page.goto('about:blank');
      await page.goto(`/#/portfolio/${tab}`);
      const region = page.getByRole('region', { name: 'Portfolio', exact: true });
      await region.getByText('Prices of ').waitFor();
      await page.waitForLoadState('networkidle');
      await expect(region.getByRole('status').filter({ hasText: /^Reading / })).toHaveCount(0);
      expect(await shift(page), tab).toBeLessThan(0.1);
    }
  } finally {
    await clearLedger(page);
  }
});
