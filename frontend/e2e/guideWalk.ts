import { expect, type Page } from '@playwright/test';

import { freshStart } from './fixtures.ts';

/** The roles a user acts on: their accessible names are what the guide must explain. */
const ROLES = new Set([
  'button',
  'tab',
  'menuitem',
  'menuitemcheckbox',
  'menuitemradio',
  'checkbox',
  'radio',
  'switch',
  'textbox',
  'searchbox',
  'combobox',
  'slider',
  'spinbutton',
]);
/** The named containers that key a control, so the interval "1 day" and the range "1 day" differ. */
const CONTAINERS = new Set([
  'toolbar',
  'navigation',
  'group',
  'region',
  'dialog',
  'alertdialog',
  'menu',
  'listbox',
  'tablist',
  'tabpanel',
  'complementary',
  'main',
  'contentinfo',
  'form',
  'radiogroup',
]);
// One line of Playwright's aria snapshot: `- role "Name" [attrs]: text`, quoted whole when the
// name has a colon (`- 'button "Chart type: Candles"'`).
const LINE = /^(\s*)- '?([a-z]+) "((?:[^"\\]|\\.)*)"/;

/** The controls `page` shows now, each as its named containers and name: `Outer › Inner › Name`. */
export async function controlsShown(page: Page): Promise<string[]> {
  const snapshot = await page.locator('body').ariaSnapshot();
  const stack: { indent: number; name: string }[] = [];
  const out: string[] = [];
  for (const line of snapshot.split('\n')) {
    const m = LINE.exec(line);
    if (!m) continue;
    const indent = m[1]?.length ?? 0;
    const role = m[2] ?? '';
    const name = (m[3] ?? '').replace(/\\(.)/g, '$1');
    while (stack.length > 0 && (stack.at(-1)?.indent ?? 0) >= indent) stack.pop();
    if (CONTAINERS.has(role)) stack.push({ indent, name });
    else if (ROLES.has(role)) out.push([...stack.map((c) => c.name), name].join(' › '));
  }
  return out;
}

/**
 * The controls once the page has settled: nothing visible says "Loading" and the same controls
 * four reads in a row (data and lazy views load after a click). Throws when `surface` does not
 * settle in 15 s, rather than reporting a half-loaded surface as stale entries.
 */
async function settled(page: Page, surface: string): Promise<string[]> {
  let last = '';
  let same = 0;
  for (let i = 0; i < 75; i++) {
    await page.waitForTimeout(200);
    const now = (await controlsShown(page)).join('\n');
    const loading = await page
      .getByText(/^Loading/)
      .filter({ visible: true })
      .count();
    same = now === last && loading === 0 ? same + 1 : 0;
    if (same === 3) return now.split('\n');
    last = now;
  }
  throw new Error(`${surface} did not settle in 15 s`);
}

/** The sidebar tabs whose controls are partly folded under their verdict card's Details. */
const FOLDED = new Set(['Forecast', 'Volatility', 'Regime', 'Risk', 'News']);

/** Opens the Details under the open analysis tab's verdict card, once it has loaded. */
async function unfold(page: Page): Promise<void> {
  await page.locator('summary', { hasText: 'Details' }).click({ timeout: 30_000 });
}

/**
 * Every control of the app's surfaces on the E2E data, mapped to the surface it was first seen
 * on: the chart view, its menus and dialogs, every sidebar tab and the other three views and
 * their tabs. A wide window, so nothing is folded away. Controls seen only in some states (an
 * error, a running backtest) are listed by hand in `docs/guide/controls.json` as `manual`.
 */
export async function walkApp(page: Page): Promise<Map<string, string>> {
  await page.setViewportSize({ width: 1920, height: 1080 });
  // No drawings left by another spec: the walk draws two and waits for none.
  const saved = await page.request.get('/api/drawings/AAPL');
  const { revision, drawings } = (await saved.json()) as { revision: number; drawings: unknown[] };
  if (drawings.length > 0) {
    await page.request.put('/api/drawings/AAPL', { data: { revision, drawings: [] } });
  }
  await freshStart(page);
  await page.getByTestId('chart-canvas').waitFor();
  const found = new Map<string, string>();
  const collect = async (surface: string) => {
    for (const key of await settled(page, surface)) if (!found.has(key)) found.set(key, surface);
  };
  const button = (name: string | RegExp) =>
    page.getByRole('button', { name, exact: typeof name === 'string' }).first();
  /** Open a surface, collect it, close it again (Escape, unless `close` says how). */
  const visit = async (
    surface: string,
    open: () => Promise<void>,
    close: () => Promise<void> = () => page.keyboard.press('Escape'),
  ) => {
    await open();
    await collect(surface);
    await close();
    await page.waitForTimeout(100);
  };
  const click = (name: string | RegExp) => () => button(name).click();
  await collect('chart');

  // The chart's toolbar menus and dialogs.
  for (const name of [
    /^Symbol search: /,
    'Compare with another symbol',
    'Minute intervals',
    /^Chart type: /,
    'Indicators',
    'Structure',
    'Alert',
    /^Chart grid: /,
    /^Layout: /,
    'Show keyboard shortcuts',
    'Take a snapshot',
    'Go to date',
    /^Watchlist: /,
    'Add symbol to the watchlist',
    'Trend line tools: all tools',
    'Gann and Fibonacci tools: all tools',
    'Patterns: all tools',
    'Forecasting and measurement tools: all tools',
    'Icons: all tools',
    'Magnet: weak or strong',
    'Learn pages',
  ]) {
    await visit(typeof name === 'string' ? name : name.source, click(name));
  }
  for (const item of ['Open layout…', 'Rename…', 'Make a copy…']) {
    await visit(item, async () => {
      await button(/^Layout: /).click();
      await page.getByRole('menuitem', { name: item }).click();
    });
  }
  await visit('command palette', () => page.keyboard.press('Control+k'));
  await visit('replay', click('Replay'), click('Exit replay'));
  // An indicator's legend row and its settings.
  for (const query of ['sma', 'rsi']) {
    await page.getByTestId('chart-canvas').click();
    await page.keyboard.press('/');
    await page.keyboard.type(query);
    await page.getByRole('dialog', { name: 'Indicators' }).getByRole('option').first().waitFor();
    await page.keyboard.press('Enter');
  }
  await page.mouse.move(0, 0);
  await collect('indicator legend');
  await visit('indicator settings', click('Edit settings: RSI 14'));
  // The settings dialog, tab by tab.
  await button('Open chart settings').click();
  for (const tab of await page.getByRole('dialog').getByRole('tab').all()) {
    await tab.click();
    await collect(`settings: ${(await tab.textContent()) ?? ''}`);
  }
  await page.keyboard.press('Escape');

  // Every sidebar tab, an analysis tab with its Details unfolded.
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  const tabs = await rail.getByRole('button', { name: /^(Show|Hide) / }).all();
  for (const label of await Promise.all(tabs.map((t) => t.getAttribute('aria-label')))) {
    const name = (label ?? '').replace(/^(Show|Hide) /, '');
    const show = rail.getByRole('button', { name: `Show ${name}` });
    if ((await show.count()) > 0)
      await visit(
        name,
        async () => {
          await show.click();
          if (FOLDED.has(name)) await unfold(page);
        },
        async () => {},
      );
  }

  // The tabs a drawing feeds: a Statistics range, then a Trade plan; both removed after.
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const at = (x: number, y: number) => [box.x + box.width * x, box.y + box.height * y] as const;
  const measureTool = async (name: string) => {
    await button('Forecasting and measurement tools: all tools').click();
    await page.getByRole('menuitemradio', { name, exact: true }).click();
  };
  await measureTool('Statistics');
  await page.mouse.move(...at(0.3, 0.3));
  await page.mouse.down();
  await page.mouse.move(...at(0.6, 0.3), { steps: 6 });
  await page.mouse.up();
  await page.keyboard.press('Escape');
  await collect('Statistics, with a range');
  await measureTool('Trade plan');
  for (const [x, y] of [
    [0.4, 0.4],
    [0.5, 0.25],
    [0.5, 0.5],
  ] as const) {
    await page.mouse.move(...at(x, y), { steps: 4 });
    await page.mouse.click(...at(x, y));
  }
  await page.keyboard.press('Escape');
  await unfold(page);
  await collect('Trade plan, with a plan');
  // Undone rather than removed: a removal leaves an Undo toast for a while.
  const undo = page
    .getByRole('toolbar', { name: 'App toolbar' })
    .getByRole('button', { name: 'Undo', exact: true });
  await undo.click();
  await undo.click();
  await expect
    .poll(async () => {
      const saved = await page.request.get('/api/drawings/AAPL');
      return ((await saved.json()) as { drawings: unknown[] }).drawings.length;
    })
    .toBe(0);

  // The other views, tab by tab.
  const views = page.getByRole('navigation', { name: 'Views' });
  for (const view of ['Markets', 'Research', 'Planner']) {
    await views.getByRole('button', { name: view }).click();
    const region = page.getByRole('region', { name: view, exact: true });
    await region.waitFor();
    await collect(view);
    for (const tab of await region.getByRole('tab').all()) {
      await tab.click();
      await collect(`${view}: ${(await tab.textContent()) ?? ''}`);
    }
  }
  return found;
}
