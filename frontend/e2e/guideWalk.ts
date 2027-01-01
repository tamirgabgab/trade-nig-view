import { expect, type Locator, type Page } from '@playwright/test';

import { removeModel, saveEdgeModel } from './agentModel.ts';
import {
  claudeOn,
  clearDrawings,
  clearLedger,
  freshStart,
  openDetails,
  openTab,
} from './fixtures.ts';
import {
  israelToday,
  LEDGER_CSV,
  seedEmployer,
  seedLedger,
  seedPapers,
  seedYearEnd,
  taxYear,
} from './ledgerSeed.ts';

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
/** A watcher on AAPL's daily bars (NT2), for the Watch board's row (NT6): its spec, the walk and
 *  the guide's shot. */
export const WATCHER = {
  symbol: 'AAPL',
  title: 'Above SMA 20',
  trigger: 'every',
  rule: {
    kind: 'watcher',
    filters: {
      indicators: [{ id: 'sma', params: { length: 20 } }],
      groups: [
        { op: 'and', rows: [{ left: { field: 'price' }, op: 'gt', right: { indicator: 0, output: 'ma' } }] },
      ],
    },
  },
}; // prettier-ignore

/** A watcher of two groups and an expression with a gate (LK7), for the Logic analyzer (LK9): its
 * spec, its demo step and the guide's screenshot. */
export const GATE = 'at_least(2, close > sma(20), rsi(14) < 60, close > open)';
export const LANES = {
  symbol: 'AAPL',
  title: 'Dip or trend',
  trigger: 'rearm',
  rule: {
    kind: 'watcher',
    rearm_bars: 3,
    filters: {
      indicators: [
        { id: 'rsi', params: { length: 14 } },
        { id: 'sma', params: { length: 20 } },
      ],
      groups: [
        {
          op: 'or',
          rows: [
            { left: { indicator: 0, output: 'rsi' }, op: 'lt', right: { value: 45 } },
            { left: { field: 'price' }, op: 'gt', right: { indicator: 1, output: 'ma' } },
          ],
        },
        { op: 'and', rows: [{ left: { expr: GATE } }] },
      ],
    },
  },
};

/** A lane's name in the Logic analyzer, the button that folds or opens it. */
export const foldOf = (lanes: Locator, name: string): Locator =>
  lanes.locator('[data-lane] button:not([aria-haspopup])').filter({ hasText: name });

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
  'search',
  'form',
  'radiogroup',
]);
// One line of Playwright's aria snapshot: `- role "Name" [attrs]: text`, quoted whole when the
// name has a colon (`- 'button "Chart type: Candles"'`), its own apostrophes then doubled.
const LINE = /^(\s*)- ('?)([a-z]+) "((?:[^"\\]|\\.)*)"/;

/** The controls `page` shows now, each as its named containers and name: `Outer › Inner › Name`. */
export async function controlsShown(page: Page): Promise<string[]> {
  const snapshot = await page.locator('body').ariaSnapshot();
  const stack: { indent: number; name: string }[] = [];
  const out: string[] = [];
  for (const line of snapshot.split('\n')) {
    const m = LINE.exec(line);
    if (!m) continue;
    const indent = m[1]?.length ?? 0;
    const role = m[3] ?? '';
    const text = m[2] === '' ? (m[4] ?? '') : (m[4] ?? '').replaceAll("''", "'");
    const name = text.replace(/\\(.)/g, '$1');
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

/** A stubbed Claude call's cost. */
const USAGE = {
  model: 'claude-opus-5-5',
  calls: 1,
  input_tokens: 10,
  output_tokens: 10,
  cache_read_tokens: 0,
  cache_write_tokens: 0,
  cost_usd: 0.01,
};

/** The sidebar tabs whose controls are partly folded under their verdict card's Details. */
const FOLDED = new Set(['forecast', 'volatility', 'regime', 'risk', 'news']);

/** Picks a tool of the measurement group and draws it through `points` (fractions of the chart). */
export async function measure(
  page: Page,
  tool: string,
  points: (readonly [number, number])[],
  drag = false,
): Promise<void> {
  const box = await page.getByTestId('chart-canvas').boundingBox();
  if (box === null) throw new Error('no chart');
  const at = (x: number, y: number) => [box.x + box.width * x, box.y + box.height * y] as const;
  await page.getByRole('button', { name: 'Forecasting and measurement tools: all tools' }).click();
  await page.getByRole('menuitemradio', { name: tool, exact: true }).click();
  const [first, ...rest] = points;
  if (first === undefined) return;
  if (drag) {
    await page.mouse.move(...at(...first));
    await page.mouse.down();
    for (const p of rest) await page.mouse.move(...at(...p), { steps: 6 });
    await page.mouse.up();
  } else {
    for (const p of points) {
      await page.mouse.move(...at(...p), { steps: 4 });
      await page.mouse.click(...at(...p));
    }
  }
  await page.keyboard.press('Escape');
  await page.mouse.move(0, 0);
}

/** Ctrl+Z (the bar's Undo leaves it below 1440 px, UX5): a drawing undone, unlike one removed,
 *  leaves no Undo toast behind. */
export async function undo(page: Page): Promise<void> {
  await page.keyboard.press('Control+z');
}

/** The ids of the ideas and practice sessions stored now, to remove the walk's own after it. */
async function stored(page: Page): Promise<Map<string, number>> {
  const ids = new Map<string, number>();
  for (const url of ['/api/ideas', '/api/practice/sessions']) {
    const rows = (await (await page.request.get(url)).json()) as { id: string; revision: number }[];
    for (const row of rows) ids.set(`${url}/${row.id}`, row.revision);
  }
  return ids;
}

/**
 * Every control of the app's surfaces on the E2E data, mapped to the surface it was first seen
 * on: the chart view, its menus and dialogs, every sidebar tab, a strategy's backtest and its
 * evaluations, the leaderboard, the synthetic symbol dialog, and the other four views with
 * their tabs and runs. A wide window, so nothing is folded away; Claude is on, its answers
 * stubbed. Controls seen only in some states (an error, a running backtest) are listed by hand
 * in `docs/guide/controls.json` as `manual`. The walk saves no strategy, and hides the ideas and
 * deletes the practice session its runs keep, so the specs after it see no new idea card. The
 * trial counts, the hidden ideas (still counted as tried) and the Position leaderboard run stay.
 */
export async function walkApp(page: Page): Promise<Map<string, string>> {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await clearDrawings(page); // the walk draws two and waits for none
  await claudeOn(page);
  await page.route('**/api/research/explain', (route) =>
    route.fulfill({ json: { text: 'An explanation.', usage: USAGE } }),
  );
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
    /^Notifications/,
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
  // What a narrow window's bar leaves out, in its More menu (UX11): at 850 px it holds it all.
  await page.setViewportSize({ width: 850, height: 1080 });
  await visit('More', click('More'));
  await page.setViewportSize({ width: 1920, height: 1080 });
  for (const item of ['Open layout…', 'Rename…', 'Make a copy…']) {
    await visit(item, async () => {
      await button(/^Layout: /).click();
      await page.getByRole('menuitem', { name: item }).click();
    });
  }
  await visit('command palette', () => page.keyboard.press('Control+k'));
  // The demo centre's window (DC1): a phase open and a note, then the report.
  await click('Demo steps')();
  const demo = page.getByRole('region', { name: 'Demo steps' });
  await demo.getByText('Phase RM').click();
  await demo.getByRole('button', { name: 'Add a note' }).click();
  await collect('the demo steps');
  await demo.getByRole('button', { name: 'Report', exact: true }).click();
  await visit(
    'the demo report',
    () => demo.getByLabel('The report').waitFor(),
    () => demo.getByRole('button', { name: 'Close' }).click(),
  );
  await visit('interval', () => page.keyboard.press(','));
  await visit('replay', click('Replay'), click('Exit replay'));
  // The cursors and an earlier period (WV2).
  await click(/^Show data window$/i)();
  await click('Place cursors A and B')();
  await collect('data window: the cursors');
  await click('Draw A over B')();
  await collect('an earlier period on the chart');
  await visit('an earlier period', click('Compare with another symbol'), async () => {
    await click(/^An earlier period of /)();
    await collect('an earlier period: the dialog');
    await page.keyboard.press('Escape');
  });
  await click(/^Remove the period /)();
  await click('Remove the cursors')();
  await click('Show watchlist')();
  // One action on several symbols (WV3): the bar, its lists and the three kinds of alerts.
  await page.locator('tr[data-symbol="MSFT"]').click({ modifiers: ['Control'] });
  await visit('several symbols: add to', click('Add to…'));
  await visit('several symbols: a new list', async () => {
    await click('Add to…')();
    await page.getByRole('menuitem', { name: 'New watchlist…' }).click();
  });
  await click('Alerts…')();
  for (const kind of await page.locator('#picked-kind option').all()) {
    await page.locator('#picked-kind').selectOption((await kind.getAttribute('value')) ?? '');
    await collect(`several symbols: alerts, ${(await kind.textContent()) ?? ''}`);
  }
  await page.keyboard.press('Escape');
  await click('Clear the selection')();
  // Find, and a replay that runs until its condition (WV1).
  await visit('find', () => page.keyboard.press('Control+f'));
  await click('Replay')();
  await click('Start at a random bar')();
  await visit('find: in a replay', click('Run until a condition'), click('Close Find'));
  await click('Exit replay')();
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
  await button('Settings').click();
  // The dialog loads with its first opening (ADR 0207): its tabs before they are listed.
  await page.getByRole('dialog', { name: 'Settings' }).getByRole('tab').first().waitFor();
  for (const tab of await page.getByRole('dialog').getByRole('tab').all()) {
    await tab.click();
    await collect(`settings: ${(await tab.textContent()) ?? ''}`);
  }
  await page.keyboard.press('Escape');

  // The rail's More tabs, its names and its right-click menu (UT2); then every button pinned
  // there, so the walk below opens each tab.
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  await visit('More tabs', click('More tabs'));
  await visit('rail names', click('Show names'), click('Hide names'));
  const pinMenu = page.getByRole('menu', { name: 'Rail buttons' });
  await visit('Rail buttons', () => rail.getByRole('button').first().click({ button: 'right' }));
  await rail.getByRole('button').first().click({ button: 'right' });
  const unpinned = pinMenu.getByRole('menuitemcheckbox', { checked: false });
  while ((await unpinned.count()) > 0) await unpinned.first().click();
  await page.keyboard.press('Escape');

  // Every sidebar tab, an analysis tab with its Details unfolded.
  const tabs = await rail.getByRole('button', { name: /^(Show|Hide) / }).all();
  for (const label of await Promise.all(tabs.map((t) => t.getAttribute('aria-label')))) {
    const name = (label ?? '').replace(/^(Show|Hide) /, '');
    const show = rail.getByRole('button', { name: `Show ${name}` });
    if ((await show.count()) > 0)
      await visit(
        name,
        async () => {
          await show.click();
          if (FOLDED.has(name)) await openDetails(page);
        },
        async () => {},
      );
  }

  // The split panel (UT3): Open below's menu, then a lower tab and its Close.
  await visit('Open below', click('Open below'));
  const lower = page
    .getByRole('menu', { name: 'Open below' })
    .getByRole('menuitemcheckbox')
    .first();
  let lowerTitle = '';
  await visit(
    'lower tab',
    async () => {
      await button('Open below').click();
      lowerTitle = (await lower.textContent()) ?? '';
      await lower.click();
    },
    () => button(`Close ${lowerTitle}`).click(),
  );

  // The Alerts tab's Watchers (NT2), and its Create watcher dialog.
  const showAlerts = rail.getByRole('button', { name: 'Show Alerts' });
  if ((await showAlerts.count()) > 0) await showAlerts.click();
  await page.getByRole('tab', { name: 'Watchers' }).click();
  await collect('Alerts: Watchers');
  await visit('Create watcher', click('Create watcher'));
  // The Follow-ups tab (NT4): empty on the E2E data.
  await page.getByRole('tab', { name: 'Follow-ups' }).click();
  await collect('Alerts: Follow-ups');
  await page.getByRole('tab', { name: 'Alerts', exact: true }).click();

  // The tabs a drawing feeds: a Statistics range, then a Trade plan; both undone after.
  await measure(
    page,
    'Statistics',
    [
      [0.3, 0.3],
      [0.6, 0.3],
    ],
    true,
  );
  await collect('Statistics, with a range');
  await measure(page, 'Trade plan', [
    [0.4, 0.4],
    [0.5, 0.25],
    [0.5, 0.5],
  ]);
  await openDetails(page);
  await collect('Trade plan, with a plan');
  // The History tab (DT1), before and after a Run, its details unfolded.
  await page.getByRole('tab', { name: 'History' }).click();
  await collect('Trade plan History');
  const history = page.getByRole('tabpanel', { name: 'History' });
  await history.getByRole('button', { name: 'Run' }).click();
  await history.getByRole('region', { name: 'Headline' }).waitFor({ timeout: 60_000 });
  await history.locator('summary', { hasText: 'Details' }).click();
  await collect('Trade plan History, after a Run');
  // Check (DT4, DT5), with a row in its list.
  await page.getByRole('tab', { name: 'Check' }).click();
  const size = page.getByRole('tabpanel', { name: 'Check' });
  await size.getByRole('table', { name: 'Sizing limits' }).waitFor({ timeout: 30_000 });
  await size.getByRole('button', { name: 'Add the drawing' }).click();
  await collect('Trade plan Check');
  // Odds (DT11), after a Run.
  await page.getByRole('tab', { name: 'Odds' }).click();
  const odds = page.getByRole('tabpanel', { name: 'Odds' });
  await odds.getByRole('button', { name: 'Run' }).click();
  await odds.getByRole('table', { name: 'Odds ranges' }).waitFor({ timeout: 120_000 });
  await collect('Trade plan Odds');
  // The Journal (DT13), with a decision recorded in Check.
  await page.getByRole('tab', { name: 'Check' }).click();
  await size.getByLabel(/Your P\(target before stop\)/).fill('60');
  await size.getByRole('button', { name: 'Record as skipped' }).click();
  await size.getByRole('status').filter({ hasText: 'Recorded as skipped' }).waitFor();
  await page.getByRole('tab', { name: 'Journal' }).click();
  await page
    .getByRole('tabpanel', { name: 'Journal' })
    .getByRole('list', { name: 'Recorded decisions' })
    .waitFor({ timeout: 30_000 });
  await collect('Trade plan Journal');
  // The Desk (DT14) on the same drawing: a step opened in place.
  await openTab(page, 'Desk');
  await page
    .getByRole('list', { name: 'Desk steps' })
    .getByRole('button', { name: /^Trigger/ })
    .click();
  await collect('Desk, the Trigger step');
  await rail.getByRole('button', { name: 'Show trade plan' }).click();
  await page.getByRole('tab', { name: 'Plan' }).click();
  await undo(page);
  await undo(page);
  await expect
    .poll(async () => {
      const saved = await page.request.get('/api/drawings/AAPL');
      return ((await saved.json()) as { drawings: unknown[] }).drawings.length;
    })
    .toBe(0);

  // Equity compare with a day picked on the chart, cleared after.
  await openTab(page, 'Equity compare');
  const equity = page.getByRole('complementary', { name: 'Watchlist and details' });
  await equity.getByRole('button', { name: 'Pick on chart' }).click();
  const canvas = await page.getByTestId('chart-canvas').boundingBox();
  if (canvas === null) throw new Error('no chart');
  await page.mouse.click(canvas.x + canvas.width * 0.6, canvas.y + canvas.height * 0.3);
  await equity.getByRole('table', { name: 'The three buyers' }).waitFor();
  await page.mouse.move(0, 0);
  await collect('Equity compare, with a day');
  // Its Sweep tab (ES3c): one parameter, then two with a sale day, and the results under the chart.
  await equity.getByRole('radio', { name: 'Sweep', exact: true }).click();
  await collect('Equity compare, Sweep');
  await equity.getByRole('combobox', { name: 'And' }).selectOption('marginal');
  await equity.getByRole('radio', { name: 'On one day' }).click();
  await collect('Equity compare, Sweep with two parameters');
  await equity.getByRole('combobox', { name: 'And' }).selectOption('');
  await equity.getByRole('radio', { name: 'After months' }).click();
  await equity.getByRole('button', { name: 'Run sweep' }).click();
  const sweep = page.getByRole('region', { name: 'Equity sweep results' });
  await sweep
    .getByRole('button', { name: /cases$/ })
    .first()
    .click();
  await sweep.getByRole('table', { name: "The bin's cases" }).waitFor();
  await collect('Equity sweep results');
  await sweep.getByRole('button', { name: 'Close the sweep results' }).click();
  await collect('Equity compare, Sweep with results closed');
  await equity.getByRole('radio', { name: 'Compare', exact: true }).click();
  await equity.getByRole('button', { name: 'Clear' }).click();

  await walkStrategy(page, collect);
  await walkSynthetic(page, collect);
  await walkTase(page, collect);

  // The calendar (LP1): the rail's page, a month and its agenda.
  await page.getByRole('button', { name: 'Open calendar' }).click();
  const calendar = page.getByRole('region', { name: 'Calendar', exact: true });
  await calendar.waitFor();
  await collect('Calendar');
  await calendar.getByRole('radio', { name: 'Agenda' }).click();
  await collect('Calendar: agenda');
  await calendar.getByRole('radio', { name: 'Month' }).click();

  // Today (UT5): the rail's page (the rail is the chart's) and its blocks.
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Chart' })
    .click();
  await page.getByRole('button', { name: 'Open today' }).click();
  await page
    .getByRole('region', { name: 'Today', exact: true })
    .getByRole('group', { name: /^Movers · / })
    .waitFor();
  await collect('Today');
  // Which cards it shows, and their order (DH6).
  await visit('Today: customize', () => button('Customize').click());
  // The background services (DH8), from the dot.
  await button('Open the status of the background services').click();
  await page
    .getByRole('region', { name: 'Status', exact: true })
    .getByRole('group', { name: 'All the time' })
    .waitFor();
  await collect('Status');
  // The open page's chip and its menu of the five pages (ER4).
  await visit('Status: pages', () => button('Page: Status').click());

  // The screener (LP9): the rail's page (the rail is the chart's), its filters, then a run's results.
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Chart' })
    .click();
  await openTab(page, 'Screener');
  const screener = page.getByRole('region', { name: 'Screener', exact: true });
  await screener.waitFor();
  await collect('Screener');
  await screener.getByRole('button', { name: 'Run screen' }).click();
  await screener.getByRole('table', { name: 'Screen results' }).waitFor();
  await collect('Screener: results');

  // The wall of charts (WV4), on that result, with a card picked.
  await screener.getByRole('button', { name: 'Wall' }).click();
  await page
    .getByRole('list', { name: /^Charts: / })
    .locator('svg')
    .first()
    .waitFor();
  await page
    .getByRole('checkbox', { name: /^Select / })
    .first()
    .click();
  await collect('Wall');

  // The Watch board (NT6): the rail's page, empty, then a watcher's row, its columns and conditions.
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Chart' })
    .click();
  await openTab(page, 'Watch board');
  const board = page.getByRole('region', { name: 'Watch board', exact: true });
  await board.getByText(/No active watchers/).waitFor();
  await collect('Watch board: empty');
  const made = (await (await page.request.post('/api/alerts', { data: WATCHER })).json()) as {
    id: string;
  };
  try {
    const row = board.getByRole('row').filter({ hasText: 'AAPL' });
    await row.getByRole('button', { name: /^(Met|Not met)/ }).click();
    await board.getByRole('table', { name: 'Conditions' }).waitFor();
    await board.getByRole('button', { name: 'Columns' }).click();
    await collect('Watch board');
    // Its rule in lanes on the chart (LK9).
    await row.getByRole('button', { name: /^Logic analyzer: / }).click();
    await page.getByRole('region', { name: 'Logic analyzer' }).locator('[data-lane]').waitFor();
    await collect('Logic analyzer');
    await button(/^Edit lane: /).click();
    await collect('Logic analyzer: a lane’s editor');
    await page.keyboard.press('Escape');
    await visit("find: a watcher's firings", click('Find its firings'), click('Close Find'));
    await page.getByRole('button', { name: 'Close the Logic analyzer' }).click();
    // Two of its numbers against each other (LK10).
    await openTab(page, 'Phase plane');
    await page.locator('#side-panel').getByLabel('Show').selectOption(WATCHER.title);
    await page.getByRole('combobox', { name: 'Across' }).waitFor();
    await collect('Phase plane: a watcher');
    // The rule as gates and wires (LK12).
    await openTab(page, 'Schematic');
    await page.locator('#side-panel [data-block]').first().waitFor();
    await collect('Schematic: a watcher');
  } finally {
    // The e2e backend is shared: the specs after the walk see no watcher.
    await page.request.delete(`/api/alerts/${made.id}`);
  }

  await walkPortfolio(page, collect);

  // Relations computed first, then the other views tab by tab (ending on the Planner), its runs.
  await walkRelations(page, collect);
  const views = page.getByRole('navigation', { name: 'Views' });
  for (const view of ['Markets', 'Sectors', 'Agents', 'Planner']) {
    await views.getByRole('button', { name: view }).click();
    const region = page.getByRole('region', { name: view, exact: true });
    await region.waitFor();
    await collect(view);
    // A symbol's menu (FL1), on one of the movers.
    if (view === 'Markets')
      await visit('the symbol menu', () =>
        region
          .getByRole('region', { name: 'Movers' })
          .getByRole('button', { name: 'AAPL', exact: true })
          .click({ button: 'right' }),
      );
    for (const tab of await region.getByRole('tab').all()) {
      await tab.click();
      await collect(`${view}: ${(await tab.textContent()) ?? ''}`);
    }
  }
  await walkPlanner(page, collect);
  await walkAgents(page, collect);
  return found;
}

/** The Portfolio (XY12): empty, then a seeded ledger with its dialogs (an account, a transaction
 *  of each kind's fields, a CSV's mapping and preview) and the split check. */
async function walkPortfolio(page: Page, collect: Collect): Promise<void> {
  // From the chart, as the other rail pages: the watch board covers the rail.
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Chart' })
    .click();
  await openTab(page, 'Portfolio');
  const region = page.getByRole('region', { name: 'Portfolio', exact: true });
  await region.getByText(/add an account, then type its transactions/).waitFor();
  await collect('Portfolio: empty');
  // RM2: with a year with a gain and a holding at a loss, for the year-end list's line.
  await seedYearEnd(page, await seedLedger(page));
  // DH4: outside the accounts, for Net worth.
  await page.request.post('/api/ledger/assets', {
    data: { name: 'Car', kind: 'vehicle', values: [{ day: '2026-01-05', amount: 80_000 }] },
  });
  const loan = { name: 'Bank loan', day: '2026-01-05', amount: 50_000, months: 36 };
  await page.request.post('/api/ledger/loans', { data: { ...loan, rate_pct: 6 } });
  await seedPapers(page);
  await page.request.put(`/api/ledger/advances/${String(taxYear() - 1)}/1`, {
    data: { paid: 100 },
  });
  try {
    // An account added in its dialog refreshes the page with the seeded one.
    await region.getByRole('button', { name: 'Add account' }).first().click();
    const account = page.getByRole('dialog', { name: 'Add account' });
    await collect('Portfolio: add account');
    await account.getByRole('textbox', { name: 'Name' }).fill('Pension');
    await account.getByRole('combobox', { name: 'Kind' }).selectOption('pension');
    await account.getByRole('button', { name: 'Add account' }).click();
    // A new account is the one shown, once it is saved: then back to the seeded one.
    const shown = region.getByRole('combobox', { name: 'Account' });
    await expect(shown.locator('option:checked')).toHaveText('Pension (Pension, ILS)');
    await shown.selectOption({ label: 'Brokerage (Brokerage, ILS)' });
    await region.getByRole('table', { name: 'Holdings' }).getByText('AAPL').waitFor();
    await region.getByText(/^Ledger health: .* to fix$/).click(); // RM4
    await region.getByRole('button', { name: 'Check splits' }).click();
    await region
      .getByText(/No split is missing|DATA_PROVIDERS|Yahoo/)
      .first()
      .waitFor();
    await collect('Portfolio');
    await region.getByRole('radio', { name: 'Map' }).check();
    await region.getByRole('radio', { name: 'Gain' }).waitFor();
    await collect('Portfolio: the holdings’ map');
    await region.getByRole('radio', { name: 'Table' }).check();
    await region.getByRole('button', { name: 'Add transaction' }).click();
    const form = page.getByRole('dialog', { name: 'Add transaction' });
    for (const kind of ['buy', 'dividend', 'split', 'fx', 'balance']) {
      await form.getByRole('combobox', { name: 'Kind' }).selectOption(kind);
      await collect(`Portfolio: add transaction (${kind})`);
    }
    await page.keyboard.press('Escape');
    // The monthly report (DH8).
    await region.getByRole('button', { name: 'Monthly report' }).click();
    await page
      .getByRole('dialog', { name: 'Monthly report' })
      .getByRole('button', { name: 'Print', exact: true })
      .waitFor();
    await collect('Portfolio: monthly report');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Import CSV' }).click();
    const dialog = page.getByRole('dialog', { name: 'Import CSV' });
    await collect('Portfolio: import, no file');
    await dialog.getByLabel(/CSV file/).setInputFiles({
      name: 'bank.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(LEDGER_CSV, 'utf8'),
    });
    await dialog.getByRole('table', { name: 'Import preview' }).waitFor();
    await collect('Portfolio: import preview');
    // UI2: the file's buys are the seeded ones; a transaction in the form again, the list filtered.
    await dialog.getByRole('combobox', { name: 'Kind “קנייה”' }).selectOption('buy');
    await dialog.getByRole('checkbox', { name: 'Import line 2 too' }).waitFor();
    await collect('Portfolio: import rows the ledger has');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Edit the buy of 05/01/2026' }).click();
    await page.getByRole('dialog', { name: 'Edit transaction' }).waitFor();
    await collect('Portfolio: edit a transaction');
    await page.keyboard.press('Escape');
    const listed = region.getByRole('region', { name: 'Transactions' });
    await listed.getByRole('combobox', { name: 'Kind' }).selectOption('buy');
    await collect('Portfolio: transactions of a kind');
    await listed.getByRole('button', { name: 'Show all' }).click();
    // XY13: a holding's own prices, the Performance tab, and the Pension's basket.
    await region.getByRole('button', { name: 'Prices of NOBARS.TA' }).click();
    await page.getByRole('dialog', { name: 'Prices of NOBARS.TA' }).waitFor();
    await collect('Portfolio: prices of a symbol with no bars');
    // DH3: many from a file.
    const prices = page.getByRole('dialog', { name: 'Prices of NOBARS.TA' });
    await prices.getByRole('button', { name: 'From a CSV file…' }).click();
    await prices.getByLabel(/^CSV file/).setInputFiles({
      name: 'prices.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from('Date,Close\n30/11/2026,10\n'),
    });
    await prices.getByRole('table', { name: 'Prices in the file' }).waitFor();
    await collect('Portfolio: prices from a file');
    await page.keyboard.press('Escape');
    // RM1: a sale tried out, in units and for an amount.
    await region.getByRole('button', { name: 'Holdings columns' }).click();
    await collect('Portfolio: the holdings’ columns');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Simulate sale of AAPL' }).click();
    const sale = page.getByRole('dialog', { name: 'Simulate a sale: AAPL' });
    await sale.getByRole('table', { name: 'What stays' }).waitFor();
    await collect('Portfolio: a simulated sale');
    await sale.getByRole('radio', { name: 'Money I need' }).click();
    await collect('Portfolio: a simulated sale for an amount');
    await page.keyboard.press('Escape');
    await region.getByRole('tab', { name: 'Performance' }).click();
    await region.getByRole('table', { name: 'Returns by period' }).waitFor();
    await collect('Portfolio: performance');
    // RM7: every account, with a fund of balances.
    const accounts = page.request.get('/api/ledger/accounts');
    const pension = ((await (await accounts).json()) as { id: number; name: string }[]).find(
      (a) => a.name === 'Pension',
    );
    await page.request.post('/api/ledger/transactions', {
      data: {
        account_id: pension?.id,
        kind: 'balance',
        currency: 'ILS',
        amount: 9000,
        day: '2026-01-05',
      },
    });
    await shown.selectOption({ index: 0 });
    await region.getByRole('tab', { name: 'Decisions' }).click();
    await region.getByRole('checkbox', { name: 'With the funds' }).waitFor();
    await collect('Portfolio: decisions');
    await shown.selectOption({ label: 'Brokerage (Brokerage, ILS)' });
    // XY14 and XY15: an account's fees and tax, the allocation with targets and a plan, the
    // targets dialog, the risk and the income and tax by year.
    await region.getByRole('button', { name: 'Fees & tax' }).click();
    await page.getByRole('dialog', { name: 'Fees & tax: Brokerage' }).waitFor();
    await collect('Portfolio: fees and tax');
    await page.keyboard.press('Escape');
    await page.request.put('/api/ledger/targets/holding', {
      data: { weights: { AAPL: 50, 'TEVA.TA': 20, 'NOBARS.TA': 10, Cash: 20 } },
    });
    await region.getByRole('tab', { name: 'Allocation' }).click();
    await region.getByRole('table', { name: 'Allocation by holding' }).waitFor();
    await region.getByRole('button', { name: 'Make plan' }).click();
    await region.getByLabel('Plan cost').waitFor();
    await collect('Portfolio: allocation and plan');
    await region.getByRole('button', { name: 'Edit targets' }).click();
    await page.getByRole('dialog', { name: 'Targets by holding' }).waitFor();
    await collect('Portfolio: targets');
    await page.keyboard.press('Escape');
    await region.getByRole('tab', { name: 'Risk' }).click();
    await region.getByRole('table', { name: 'Warning rules' }).waitFor();
    await region.getByRole('radio', { name: 'Last 1,000 days' }).waitFor();
    await collect('Portfolio: risk');
    // RM5: the episodes, a shock, the apartment, the hedge and a holding's stand-in.
    await region.getByRole('tab', { name: 'Stress' }).click();
    await region.getByRole('table', { name: 'The month', exact: true }).waitFor();
    await region.getByRole('combobox', { name: 'Apartment' }).selectOption({ index: 1 });
    await collect('Portfolio: stress');
    await region.getByRole('button', { name: /^Change the stand-in of AAPL/ }).click();
    await page.getByRole('dialog', { name: 'Stand-in of AAPL' }).waitFor();
    await collect('Portfolio: a stand-in');
    await page.keyboard.press('Escape');
    await region.getByRole('tab', { name: 'Income & tax' }).click();
    await region.getByRole('form', { name: 'Loss carried from before the ledger' }).waitFor();
    await region.getByRole('table', { name: "Funds' yearly fees" }).waitFor();
    await region.getByRole('checkbox', { name: /^Count MSFT/ }).waitFor();
    await region.getByRole('table', { name: 'Now, or wait' }).waitFor();
    await collect('Portfolio: income and tax');
    // RM3: the sales of the account abroad, a half-year of them reported.
    const papers = region.getByRole('region', { name: 'Tax papers' });
    await papers.getByRole('combobox', { name: 'Tax year' }).selectOption(String(taxYear() - 1));
    await papers.getByRole('button', { name: 'Unmark as reported' }).waitFor();
    await papers.getByRole('button', { name: 'Mark as reported', exact: true }).waitFor();
    // TX2: a closed year, with the sales of the account abroad.
    await region
      .getByRole('combobox', { name: 'Year', exact: true })
      .selectOption(String(taxYear() - 1));
    await region.getByRole('button', { name: 'See the tax papers' }).waitFor();
    await collect('Portfolio: tax papers');
    await region.getByRole('tab', { name: 'Net worth' }).click();
    // DH4: an asset, a loan (typed before the walk) and the bank's balance of the mortgage.
    await region
      .getByRole('combobox', { name: 'Apartment' })
      .selectOption('The Planner’s Apartment tab');
    await region.getByRole('button', { name: 'Edit Car' }).waitFor();
    await region.getByRole('button', { name: /^Mortgage balance/ }).waitFor();
    await collect('Portfolio: net worth');
    await region.getByRole('button', { name: 'Edit Car' }).click();
    await page.getByRole('dialog', { name: 'Edit Car' }).waitFor();
    await collect('Portfolio: an asset');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Edit Bank loan' }).click();
    const terms = page.getByRole('dialog', { name: 'Edit Bank loan' });
    await terms.getByRole('combobox', { name: 'Rate' }).selectOption('Variable');
    await terms.getByRole('button', { name: 'Add a day' }).click();
    await collect('Portfolio: a loan');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: /^Mortgage balance/ }).click();
    await page.getByRole('dialog', { name: /^Mortgage balance/ }).waitFor();
    await collect('Portfolio: a mortgage balance');
    await page.keyboard.press('Escape');
    await region.getByRole('tab', { name: 'Holdings' }).click();
    await region
      .getByRole('combobox', { name: 'Account' })
      .selectOption({ label: 'Pension (Pension, ILS)' });
    await region.getByRole('button', { name: 'Set basket' }).click();
    await page.getByRole('dialog', { name: 'Basket of Pension' }).waitFor();
    await collect('Portfolio: basket');
    await page.keyboard.press('Escape');
    // RM9: a thesis with an earlier version, the rules on, a sale of today that breaks one.
    for (const why of ['Cheap', 'Still cheap']) {
      await page.request.post('/api/ledger/theses/AAPL', { data: { why, sell_when: 'Dear' } });
    }
    for (const [rule, value] of Object.entries({ weight: 1, held: 3650, fee: 0.1 })) {
      await page.request.put(`/api/ledger/rules/${rule}`, { data: { value } });
    }
    const seeded = ((await (await accounts).json()) as { id: number; name: string }[]).find(
      (a) => a.name === 'Brokerage',
    );
    const sold = await page.request.post('/api/ledger/transactions', {
      data: {
        account_id: seeded?.id,
        kind: 'sell',
        currency: 'USD',
        symbol: 'AAPL',
        units: 1,
        price: 130,
        fee: 1,
        day: israelToday(),
      },
    });
    expect(sold.ok()).toBe(true);
    await page.reload();
    await shown.selectOption({ index: 0 });
    const theses = region.getByRole('table', { name: 'Theses' });
    await theses.getByText('Still cheap').waitFor();
    // The reload says the walk's strategy draft is back, for a few seconds.
    await page.getByRole('button', { name: 'Discard', exact: true }).waitFor({ state: 'hidden' });
    await collect('Portfolio: theses');
    await region.getByRole('button', { name: 'Edit the thesis of AAPL' }).click();
    await page.getByRole('dialog', { name: 'Thesis of AAPL' }).waitFor();
    await collect('Portfolio: a thesis');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Write a thesis of another symbol' }).click();
    await page.getByRole('dialog', { name: 'Write a thesis' }).waitFor();
    await collect('Portfolio: a thesis of another symbol');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Add transaction' }).click();
    await form.getByRole('combobox', { name: 'Account' }).selectOption({ label: 'Brokerage' });
    await form.getByRole('textbox', { name: 'Symbol' }).fill('JPM');
    await form.getByRole('spinbutton', { name: 'Units' }).fill('1');
    await form.getByRole('spinbutton', { name: 'Price per unit' }).fill('100');
    await form.getByRole('spinbutton', { name: 'Commission' }).fill('5');
    await form.getByRole('status', { name: 'Your rules it breaks' }).waitFor();
    await form.getByText(/^Write why you buy JPM/).click();
    await collect('Portfolio: a buy with a thesis and a broken rule');
    await form.getByRole('combobox', { name: 'Kind' }).selectOption('sell');
    await form.getByRole('textbox', { name: 'Symbol' }).fill('AAPL');
    await form.getByRole('combobox', { name: 'Is this the reason?' }).waitFor();
    await collect('Portfolio: a sale and the reason written');
    await page.keyboard.press('Escape');
    await region.getByRole('tab', { name: 'Decisions' }).click();
    await region.getByRole('table', { name: 'Trades that broke a rule' }).waitFor();
    await collect('Portfolio: my rules, since');
    await region.getByRole('radio', { name: 'Before it' }).click();
    await collect('Portfolio: my rules, before');
    // RM10: the employer's shares, Stress with them, and a goal.
    await seedEmployer(page);
    await page.reload();
    await page.getByRole('button', { name: 'Discard', exact: true }).waitFor({ state: 'hidden' });
    await region.getByRole('tab', { name: 'Holdings' }).click();
    await region.getByRole('table', { name: 'Employer’s shares' }).waitFor();
    await collect('Portfolio: the employer’s shares');
    await region.getByRole('button', { name: /^Edit AAPL RSU of/ }).click();
    await collect('Portfolio: a grant');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Add a grant or a purchase' }).click();
    const award = page.getByRole('dialog', { name: 'Add employer’s shares' });
    await award.getByRole('radio', { name: 'ESPP purchase' }).click();
    await collect('Portfolio: a purchase');
    await page.keyboard.press('Escape');
    await region.getByRole('button', { name: 'Fill from the Equity tab' }).click();
    await page.getByRole('dialog', { name: 'Fill from the Equity tab' }).waitFor();
    await collect('Portfolio: filled from the Equity tab');
    await page.keyboard.press('Escape');
    await region.getByRole('tab', { name: 'Stress' }).click();
    await region.getByRole('checkbox', { name: 'With your employer’s shares' }).waitFor();
    await region.getByRole('table', { name: 'The month', exact: true }).waitFor();
    await collect('Portfolio: stress with the employer’s shares');
    await region.getByRole('tab', { name: 'Goals' }).click();
    await region.getByRole('button', { name: 'Edit Home' }).click();
    await page.getByRole('dialog', { name: 'Edit Home' }).waitFor();
    await collect('Portfolio: a goal');
    await page.keyboard.press('Escape');
    // RM11: the way to it, in the worlds its odds are counted from.
    await region.getByRole('button', { name: 'Show the way to Home' }).click();
    await region.getByRole('img', { name: /^The way to Home/ }).waitFor();
    await collect('Portfolio: goals');
    await region.getByRole('tab', { name: 'Holdings' }).click();
    // Where a number comes from (WV8), a step down.
    await region
      .locator('[data-explained]')
      .first()
      .click({ modifiers: ['Alt'] });
    const box = page.getByRole('dialog', { name: /^Where / });
    await box.getByRole('button', { name: /^Brokerage/ }).click();
    await box.getByRole('button', { name: /^AAPL/ }).click();
    await box.getByText('= Units × Close × Dollar rate').waitFor();
    await collect('Portfolio: where a number comes from');
    await page.keyboard.press('Escape');
    // The page of a day (WV6): one with a sale and a headline.
    await page.goto('/#/day/2026-01-07');
    const day = page.getByRole('region', { name: 'Day', exact: true });
    await day.getByRole('table', { name: 'What moved it' }).waitFor();
    await day.getByRole('group', { name: 'Your note' }).waitFor();
    await collect('Day');
    // The page of a symbol (WV7): one held, and the search that picks another.
    await page.goto('/#/symbol/AAPL');
    const symbol = page.getByRole('region', { name: 'Symbol', exact: true });
    await symbol.getByRole('table', { name: 'What you hold' }).waitFor();
    await symbol.getByRole('group', { name: /^What you did · / }).waitFor();
    await symbol.getByRole('group', { name: 'Headlines' }).getByRole('link').first().waitFor();
    await collect('Symbol');
    await symbol.getByRole('button', { name: 'Change symbol' }).click();
    await page.getByRole('dialog', { name: 'Open the page of a symbol' }).waitFor();
    await collect('Symbol: another');
    await page.keyboard.press('Escape');
    // The Planner's Mortgage tab (MG2) here, while the ledger has a holding to sell for it.
    await walkMortgage(page, collect);
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
}

/** Sectors › Relations once computed (QB5): its group, map, clusters and breaks. Recompute here,
 *  so the walk sees the same screen whether another spec ran it first or not. */
async function walkRelations(page: Page, collect: Collect): Promise<void> {
  await page
    .getByRole('navigation', { name: 'Views' })
    .getByRole('button', { name: 'Sectors' })
    .click();
  const region = page.getByRole('region', { name: 'Sectors', exact: true });
  await region.getByRole('tab', { name: 'Relations' }).click();
  const recompute = region.getByRole('button', { name: 'Recompute', exact: true });
  await recompute.click();
  await expect(recompute).toBeEnabled({ timeout: 120_000 }); // the run (and its Cancel) ended
  await region.getByRole('img', { name: /minimum spanning tree/ }).waitFor();
  await collect('Sectors: Relations, computed');
}

type Collect = (surface: string) => Promise<void>;

/** The Agents view with a long-term model (agentModel.ts): its board and a past day's, a paper
 *  agent's replay, an account started, updated, paused, resumed and retired, and a portfolio's
 *  start panel. The model, its symbols, the agent and the account are deleted after, also when
 *  the walk fails. */
async function walkAgents(page: Page, collect: Collect): Promise<void> {
  let name: string | null = null;
  try {
    name = await saveEdgeModel(page.request);
    await page
      .getByRole('navigation', { name: 'Views' })
      .getByRole('button', { name: 'Agents' })
      .click();
    const view = page.getByRole('region', { name: 'Agents', exact: true });
    const button = (where: Locator, label: string) =>
      where.getByRole('button', { name: label, exact: true });

    // A board with its tickets, then a past day's (the tab walk above left Reviews open: UX5
    // keeps a page's tab).
    await view.getByRole('tab', { name: 'Recommendations' }).click();
    await view
      .getByRole('radiogroup', { name: 'Profile' })
      .getByRole('radio', { name: 'Long-term' })
      .click();
    await expect(view.getByLabel('Model')).toHaveValue(name, { timeout: 60_000 });
    await view.getByRole('article').waitFor({ timeout: 60_000 });
    // The meta-label filter's card once walked (AG6): its curve's Scale.
    await view
      .getByRole('region', { name: 'Meta-label filter' })
      .getByText(/^The newest /)
      .waitFor({ timeout: 120_000 });
    await collect('Agents: a board');
    // The Strategy tab's Leaderboard lists that model too. The walk reloaded on a page since it was
    // on the chart, which is not mounted under one until it is visited (DH2).
    const views = page.getByRole('navigation', { name: 'Views' });
    await views.getByRole('button', { name: 'Chart' }).click();
    await openTab(page, 'Strategy');
    await page.locator('#side-panel').getByText(name).first().waitFor();
    await collect('Strategy: a saved model in the Leaderboard');
    await views.getByRole('button', { name: 'Agents' }).click();
    await view.getByLabel('As of', { exact: true }).fill('30/06/2005');
    await view.getByLabel('As of', { exact: true }).press('Enter');
    await view.getByText('as of 30/06/2005').waitFor({ timeout: 60_000 });
    await collect('Agents: a past day');
    await button(view, 'Last closed bar').click();

    // A paper agent: the panel, then a replay of 2005 and 2006, run.
    await view.getByRole('tab', { name: 'Paper agents' }).click();
    await button(view, 'New paper agent').click();
    const panel = view.getByRole('complementary', { name: 'New paper agent' });
    await panel.getByLabel('Name').fill('Guide replay');
    await panel.getByLabel('Model').selectOption(name);
    await panel.getByText(/^Its symbols/).waitFor();
    await collect('Agents: a new paper agent');
    await panel.getByLabel('Start', { exact: true }).fill('03/01/2005');
    await panel.getByLabel('Start', { exact: true }).press('Enter');
    await panel.getByLabel('End', { exact: true }).fill('29/12/2006');
    await panel.getByLabel('End', { exact: true }).press('Enter');
    await button(panel, 'Create the agent').click();
    const agent = view.getByRole('region', { name: 'Guide replay' });
    await button(agent, 'Run to the last closed bar').click();
    await agent.getByText('Since start').waitFor({ timeout: 60_000 });
    for (const tab of await agent.getByRole('tab').all()) {
      await tab.click();
      await collect(`a paper agent: ${(await tab.textContent()) ?? ''}`);
    }
    await button(agent, 'Delete').click();
    await collect('a paper agent: delete');
    await button(page.getByRole('alertdialog'), 'Cancel').click();

    // An account: the start panel, then started, updated, paused, resumed, reset's question,
    // retired, and shown among the earlier ones.
    await view.getByRole('tab', { name: 'Accounts' }).click();
    const accounts = view.getByRole('tabpanel', { name: 'Accounts' });
    await accounts.getByRole('button', { name: /^Long-term/ }).click();
    await button(accounts, 'Start an account').click();
    const start = view.getByRole('complementary', { name: 'Start the Long-term account' });
    await expect(start.getByLabel('Model')).toHaveValue(name);
    await collect('Agents: start an account');
    await start.getByLabel('I have seen this').check(); // its robustness was not checked (BT3)
    await button(start, 'Start the account').click();
    const account = view.getByRole('region', { name: 'Long-term account' });
    // Starting runs the model to now: slow on the Windows runner.
    await account.waitFor({ timeout: 60_000 });
    await button(accounts, 'Update now').click();
    await expect(accounts.getByRole('status')).toContainText(/Ran|Nothing new/, {
      timeout: 60_000,
    });
    for (const tab of await account.getByRole('tab').all()) {
      await tab.click();
      // The evaluation (AG5) reads its run first: its Compare with once it is in.
      if ((await tab.textContent())?.startsWith('Track record'))
        await account
          .getByLabel('Compare with')
          .or(account.getByText('Its track record starts with its first run.'))
          .waitFor({ timeout: 60_000 });
      await collect(`an account: ${(await tab.textContent()) ?? ''}`);
    }
    await button(account, 'Pause').click();
    await button(account, 'Resume').waitFor();
    await collect('an account, paused');
    await button(account, 'Resume').click();
    await button(account, 'Reset').click();
    await collect('an account: reset');
    await button(page.getByRole('dialog'), 'Cancel').click();
    await button(account, 'Retire').click();
    await collect('an account: retire');
    const retire = page.getByRole('dialog');
    await retire.getByLabel(/^Why, in your words/).fill('The walk is over');
    await button(retire, 'Retire the account').click();
    const earlier = accounts.getByRole('navigation', { name: 'Earlier accounts' });
    await earlier.getByRole('button').first().click();
    await view.getByRole('region', { name: 'Long-term account' }).waitFor();
    await collect('an account, retired');

    // A portfolio (AG4): its start panel, closed without starting.
    await accounts.getByRole('button', { name: /^Portfolio / }).click();
    await button(accounts, 'Start a portfolio').click();
    const portfolio = view.getByRole('complementary', { name: 'Start a portfolio' });
    await portfolio.getByRole('checkbox').first().waitFor();
    await collect('Agents: start a portfolio');
    await button(portfolio, 'Cancel').click();

    // A trend portfolio's (BT4), opened with no stop rule, and every bot by its stage.
    const trend = await page.request.post('/api/accounts/trend', {
      data: { name: 'Guide trend', way: 'fixed', stop_below_band: false },
    });
    expect(trend.ok(), await trend.text()).toBe(true);
    const { id } = (await trend.json()) as { id: string };
    await button(accounts, 'Update now').click(); // the page did not open it: its list is read anew
    await accounts.getByRole('button', { name: 'Portfolio 1 running' }).waitFor();
    await view.getByRole('tab', { name: 'Home' }).click();
    await button(view.getByRole('table', { name: 'Paper accounts' }), 'Guide trend').click();
    const portfolioAccount = view.getByRole('region', { name: 'Guide trend' });
    await button(portfolioAccount, 'Add the stop rule').click();
    await collect('a trend portfolio’s account: add the stop rule');
    await button(page.getByRole('alertdialog'), 'Cancel').click();
    await page.request.post(`/api/accounts/${id}/retire`, { data: { reason: 'The walk is over' } });
    await view.getByRole('tab', { name: 'Home' }).click();
    await view.getByText(/^Failure log: /).click();
    await view.getByRole('table', { name: 'Failure log' }).waitFor();
    await collect('Agents: Home');
  } finally {
    await removeModel(page.request, name);
  }
}

/** The Strategy tab: an example's sizes, editor, backtest, research, evaluations, watchlist runs
 *  and practice; a Python file; a new rules strategy; a leaderboard run. */
async function walkStrategy(page: Page, collect: Collect): Promise<void> {
  const before = await stored(page);
  try {
    await page.getByRole('button', { name: 'Show strategy' }).click();
    const tab = page.getByRole('region', { name: 'Strategy' });
    const strategy = tab.getByRole('combobox', { name: 'Strategy' });
    const panel = page.getByRole('region', { name: 'Results panel' });
    const button = (name: string) => tab.getByRole('button', { name, exact: true });
    /** Clicks `name` in `where`, waits for `landmark`, collects. */
    const run = async (where: Locator, name: string, landmark: Locator, surface: string) => {
      await where.getByRole('button', { name, exact: true }).click();
      await landmark.waitFor({ timeout: 180_000 }); // a leaderboard on a CI runner
      await collect(surface);
    };
    // UX8: every section unfolded from its anchor, then the profile's "i" and the leaderboard's "?".
    const anchors = tab.getByRole('navigation', { name: 'Strategy sections' });
    for (const name of ['Evaluate', 'Leaderboard', 'Ideas']) {
      await anchors.getByRole('button', { name }).click();
    }
    await collect('Strategy');
    await button('About the Position profile').click();
    await collect('Strategy: the profile facts');
    await page.keyboard.press('Escape');
    await button('How the leaderboard ranks').click();
    await collect('Strategy: the leaderboard method');
    await page.keyboard.press('Escape');
    await strategy.selectOption({ label: 'Example: MA 20/50 cross with the weekly trend' });
    await collect('Strategy: an example');
    await tab.getByText('More costs').click();
    for (const kind of ['units', 'money', 'risk', 'volatility', 'equity']) {
      await tab.getByLabel('Position size').selectOption(kind);
      await collect(`Strategy: size by ${kind}`);
    }
    await tab.getByLabel('Cap the one-bar 99% VaR').check();
    await collect('Strategy: a VaR cap');
    await tab.getByLabel('Cap the one-bar 99% VaR').uncheck();
    await button('Show signals on the chart').click();
    await collect('Strategy: signals');
    await button('Hide signals').click();
    await button('Edit rules').click();
    await collect('Strategy: the rule editor');
    await button('Done editing').click();

    await run(tab, 'Run backtest', panel.getByRole('tab', { name: 'Overview' }), 'backtest');
    for (const name of ['Performance', 'Trades', 'Calendar', 'Risk over time']) {
      await panel.getByRole('tab', { name }).click();
      await collect(`backtest: ${name}`);
    }
    const research = tab.getByRole('region', { name: 'Research results' });
    await run(tab, 'Research', research.getByRole('table', { name: 'By year' }), 'research');
    await run(research, 'Explain in words', research.getByText('An explanation.'), 'explained');
    const evaluate = tab.getByRole('region', { name: 'Evaluate', exact: true });
    await run(evaluate, 'Sweep', panel.getByRole('table', { name: 'Sweep' }), 'sweep');
    await run(evaluate, 'Walk-forward', panel.getByRole('table', { name: 'Windows' }), 'walk');
    const redrawn = panel.getByRole('table', { name: 'The trades redrawn' });
    await run(evaluate, 'Luck & skill', redrawn, 'luck');
    const watchlist = tab.getByRole('region', { name: 'Across the watchlist' });
    await run(watchlist, 'Run on watchlist', panel.getByRole('table', { name: 'Symbols' }), 'run');
    for (const name of ['All symbols together', 'Sectors']) {
      await panel.getByRole('tab', { name }).click();
      await collect(`watchlist: ${name}`);
    }
    await run(watchlist, 'Screen', panel.getByRole('table', { name: 'Screener' }), 'screener');

    // Practice in a replay: a buy, a few bars, the end.
    await page.getByRole('button', { name: 'Replay', exact: true }).click();
    const bar = page.getByRole('toolbar', { name: 'Bar replay' });
    await bar.getByRole('button', { name: 'Start at a random bar' }).click();
    await bar.getByRole('button', { name: 'Practice' }).click();
    await bar.getByRole('button', { name: 'Buy' }).click();
    for (let i = 0; i < 4; i += 1) await bar.getByRole('button', { name: 'Next bar' }).click();
    await collect('practice');
    await run(bar, 'End practice', panel.getByRole('table', { name: 'Practice' }), 'practiced');
    await page.getByRole('button', { name: 'Exit replay' }).click();
    await panel.getByRole('button', { name: 'Close the results' }).click();
    await button('Hide trades on the chart').click();
    await collect('backtest, its results closed');
    await button('Show trades on the chart').click();

    await strategy.selectOption({ label: 'breakout_weekly_trend.py' });
    await collect('Strategy: a Python file');
    await strategy.selectOption({ label: 'New rules strategy' });
    await collect('Strategy: new rules');

    // A small leaderboard run, on a profile no spec runs (B7a's is Long-term).
    const board = tab.getByRole('region', { name: 'Leaderboard', exact: true });
    await board.getByRole('radio', { name: 'Position' }).click();
    // Exact: a retry finds the first attempt's results, whose tables are named "Symbols of …".
    await board.getByLabel('Symbols', { exact: true }).fill('AAPL');
    await board.getByLabel('In sample, years').fill('5');
    await board.getByLabel('Out of sample, years').fill('2');
    await board.getByLabel('Out of sample, years').blur();
    // The run's end, not its first results: a slow runner still shows its Stop (a manual entry).
    // Its start too: on a retry the first attempt's results stand before this run begins.
    await board.getByRole('button', { name: 'Run', exact: true }).click();
    const stop = board.getByRole('button', { name: 'Stop', exact: true });
    await stop.waitFor();
    await stop.waitFor({ state: 'hidden', timeout: 180_000 });
    await board.getByText('is seen only by the chosen model').waitFor();
    await collect('leaderboard');
    // The Portfolio board (BT2), and a row's robustness check (BT3).
    await board.getByRole('radio', { name: 'Portfolio' }).click();
    await board.getByLabel('Symbols', { exact: true }).fill('SPY, XLK, XLF, JPM');
    await board.getByLabel('In sample, years').fill('1');
    await board.getByLabel('Out of sample, years').fill('0.5');
    await board.getByLabel('Out of sample, years').blur();
    await board.getByRole('button', { name: 'Run', exact: true }).click();
    await stop.waitFor();
    await stop.waitFor({ state: 'hidden', timeout: 120_000 });
    await board.getByRole('button', { name: 'Check robustness', exact: true }).click();
    await board
      .getByRole('button', { name: 'Check robustness again' })
      .waitFor({ timeout: 60_000 });
    await collect('the Portfolio board');
    await board.getByRole('button', { name: 'Open a paper account', exact: true }).click();
    await collect('open a trend portfolio’s account'); // I have seen this: no check passes it all
    await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
  } finally {
    // Also after a failure, so a retry or the specs after it see no idea card of the walk's.
    for (const [key, revision] of await stored(page)) {
      if (before.has(key)) continue;
      const deleted = await page.request.delete(`${key}?revision=${String(revision)}`);
      expect(deleted.ok(), `DELETE ${key}`).toBe(true);
    }
  }
}

/** The synthetic symbol dialog, kind by kind (closed without creating one). */
async function walkSynthetic(page: Page, collect: Collect): Promise<void> {
  await page.getByRole('button', { name: /^Symbol search: / }).click();
  await page
    .getByRole('dialog', { name: 'Symbol search' })
    .getByRole('button', { name: 'New synthetic symbol…' })
    .click();
  const dialog = page.getByRole('dialog', { name: 'New synthetic symbol' });
  await collect('synthetic: a lab scenario');
  await dialog.getByLabel('Kind').selectOption('dwelling');
  await dialog.getByLabel('Between months').selectOption('causal');
  await collect('synthetic: dwelling');
  await dialog.getByLabel('Kind').selectOption('parametric');
  await dialog.getByText('Layers: memory, jumps, GARCH').click();
  for (const shape of ['student_t', 'skew_normal']) {
    await dialog.getByLabel('Distribution', { exact: true }).selectOption(shape);
    await collect(`synthetic: parametric, ${shape}`);
  }
  await dialog.getByText('Fit to a symbol').click();
  await collect('synthetic: parametric, fit to a symbol');
  await dialog.getByLabel('Kind').selectOption('shuffle');
  await collect('synthetic: shuffle');
  await dialog.getByLabel('Method').selectOption('stationary');
  await dialog.getByLabel('Rescale').selectOption('yes');
  await collect('synthetic: resampled, rescaled');
  await dialog.getByRole('button', { name: 'Cancel' }).click();
}

/** Find a Tel Aviv security (XY11b): Yahoo's recorded answer and a result's card, closed without
 *  adding it. */
async function walkTase(page: Page, collect: Collect): Promise<void> {
  await page.getByRole('button', { name: /^Symbol search: / }).click();
  await page
    .getByRole('dialog', { name: 'Symbol search' })
    .getByRole('button', { name: 'Find a Tel Aviv security…' })
    .click();
  const dialog = page.getByRole('dialog', { name: 'Find a Tel Aviv security' });
  await dialog.getByRole('textbox').fill('Elbit');
  await dialog.getByRole('button', { name: 'Search Yahoo' }).click();
  await dialog.getByRole('button', { name: /^ESLT\.TA/ }).click();
  await expect(dialog.getByRole('button', { name: 'Add ESLT.TA' })).toBeVisible();
  await collect('a Tel Aviv security found on Yahoo');
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
}

/** The Hindsight tab (MX3a, MX4): what each choice of its form shows, and a run's tables and files. */
async function walkHindsight(planner: Locator, collect: Collect): Promise<void> {
  await planner.getByRole('tab', { name: 'Hindsight' }).click();
  const tab = planner.getByRole('tabpanel', { name: 'Hindsight' });
  for (const fold of ['Paste exact dates', 'Limits', 'Cash', 'Costs', 'Tax, dollar and CPI']) {
    await tab.locator('summary').filter({ hasText: fold }).click();
  }
  await tab.getByLabel('Deposit date 1', { exact: true }).fill('01/03/2021');
  await tab.getByRole('button', { name: 'Add a repeated deposit' }).click();
  await tab.getByLabel('Repeated from 1', { exact: true }).fill('01/06/2021');
  await tab.getByLabel('The amount 1').selectOption('Rises');
  await tab.getByLabel('Buy', { exact: true }).selectOption('n');
  await tab.getByLabel('Switch', { exact: true }).selectOption('n');
  await tab.getByLabel('Money that waits earns').selectOption('rate');
  await tab.getByLabel('Inflation', { exact: true }).selectOption('assumed');
  await tab.getByLabel('Count the surtax, 3% and 2% more on capital').check();
  await collect('Planner: Hindsight, a rising deposit');
  await tab.getByLabel('The amount 1').selectOption('One amount after another');
  await tab.getByLabel('Amounts 1', { exact: true }).fill('1000, 2000');
  await tab.getByLabel('Money that waits earns').selectOption('boi');
  await tab.getByLabel('Tickers to add').fill('nvda');
  await tab.getByLabel('Tickers to add').press('Enter');
  await tab.getByLabel('Buy', { exact: true }).selectOption('12');
  await tab.getByLabel('Switch', { exact: true }).selectOption('12');
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await tab
    .getByRole('button', { name: 'Download CSV: hindsight actions' })
    .waitFor({ timeout: 60_000 });
  // A colour of one's own, and a day of the table marked on the graph (MX3b).
  await tab.getByLabel('Colour of NVDA').fill('#ff8800');
  await tab
    .getByRole('table', { name: 'What was done, by date' })
    .getByRole('button', { name: '2022', exact: true })
    .click();
  await collect('Planner: Hindsight, a run');
  // The comparisons and the other periods, each on its own button (MX5, MX6).
  for (const [button, csv] of [
    ['Show the ladder', 'ladder'],
    ['Compare the rhythms', 'often'],
    ['Show what each input costs', 'costs'],
    ['Compare the ways to deposit', 'schedules'],
    ['Find the best days to deposit', 'timing'],
    ['Draw the map', 'map'],
    ['Run every start', 'starts'],
    ['Compare with a study fund', 'fund'],
    ['Run the ways that know nothing', 'known'],
  ] as const) {
    await tab.getByRole('button', { name: button }).click();
    await tab
      .getByRole('button', { name: `Download CSV: hindsight ${csv}` })
      .waitFor({ timeout: 90_000 });
  }
  await tab
    .getByRole('button', { name: /^From .*, 1 year$/ })
    .first()
    .click();
  await tab.getByRole('table', { name: 'The numbers of this period' }).waitFor({ timeout: 60_000 });
  await collect('Planner: Hindsight, compared');
  await tab.getByRole('button', { name: 'Pick from an index or ETFs' }).click();
  await tab.getByLabel('Find a name or a ticker').waitFor();
  await collect('Planner: Hindsight, picking from a list');
  await tab.getByRole('button', { name: 'Close the lists' }).click();
  // The limits, one way after another, and the best days.
  const split = tab.getByLabel('How the money is split');
  await split.selectOption('Each stock within a range');
  await tab.getByText('A range of its own for a stock').click();
  await tab.getByLabel('NVDA at most %').fill('30');
  await collect('Planner: Hindsight, a range');
  await split.selectOption('My own weights');
  await tab.getByRole('button', { name: 'Split evenly' }).click();
  await tab.getByLabel('The weights are kept').selectOption('band');
  await tab.getByRole('button', { name: 'Run again' }).click();
  await tab.getByRole('list', { name: 'The weights' }).waitFor({ timeout: 60_000 });
  await collect('Planner: Hindsight, my own weights');
  await split.selectOption('All of it in the best stock');
  await tab.getByLabel('Limit the switches').check();
  await collect('Planner: Hindsight, at most so many switches');
  await tab.getByLabel('Limit the switches').uncheck();
  await tab.getByLabel('Decide', { exact: true }).selectOption('best');
  await collect('Planner: Hindsight, the best days');
  await tab.getByLabel('Decide', { exact: true }).selectOption('calendar');
  // More deposits than a table holds: one line, and its button.
  await tab
    .getByLabel('Dates and amounts')
    .fill(Array.from({ length: 31 }, (_, k) => `2022-03-${String(k + 1)} 100`).join('\n'));
  await tab.getByRole('button', { name: 'Add these deposits' }).click();
  await collect('Planner: Hindsight, many deposits');
}

/** The Mortgage tab (MG2 to MG4): the fields its choices show, a run with a holding's money, its
 *  worlds, every start in history; and a refinancing, today and in every month in history. */
async function walkMortgage(page: Page, collect: Collect): Promise<void> {
  await page.goto('/#/planner/mortgage');
  const tab = page.getByRole('tabpanel', { name: 'Mortgage' });
  await tab.getByLabel('Bank of Israel rate from the repayment on').selectOption('Typed');
  for (const when of ['on the day', 'at the grant'])
    await tab.getByLabel(`Average rate of new mortgages ${when}`).selectOption('Typed');
  await tab.getByLabel('It comes from').selectOption('A sale of one of my holdings');
  await tab.getByLabel('Holding').selectOption('AAPL, Brokerage');
  await tab.getByLabel('Sold at the last close').uncheck();
  await collect('Planner: Mortgage, typed values');
  await tab.getByLabel('Amount repaid ₪').fill('500');
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await tab.getByRole('table', { name: 'What is sold' }).waitFor({ timeout: 60_000 });
  await tab.getByRole('button', { name: 'Draw worlds of the rate and the CPI' }).click();
  await tab.getByRole('row', { name: /^Drawn worlds: half/ }).waitFor({ timeout: 60_000 });
  await collect('Planner: Mortgage, a run');
  // MG3: every start in history, into the ledger's one holding.
  await tab.getByLabel('The money goes into').selectOption('Today’s portfolio');
  await tab.getByLabel('A start every').selectOption('12 months');
  await tab.getByRole('button', { name: 'Run every start' }).click();
  await tab.getByRole('table', { name: 'Every length' }).waitFor({ timeout: 60_000 });
  await collect('Planner: Mortgage, every start');
  // MG4: track 1 into another kind, with every value typed.
  await tab.getByRole('radio', { name: 'Refinance' }).click();
  await tab.getByLabel('Track 1 is replaced by').selectOption('variable');
  for (const what of ['rate', 'length'])
    await tab.getByLabel(`Track 1 new ${what}`, { exact: true }).selectOption('Typed');
  await tab.locator('summary').filter({ hasText: 'The fee’s average rates' }).first().click();
  for (const when of ['on the day', 'at the grant'])
    await tab.getByLabel(`Track 1: Average rate of new mortgages ${when}`).selectOption('Typed');
  await tab.getByRole('button', { name: 'Run', exact: true }).click();
  await tab.getByRole('table', { name: 'Track by track' }).waitFor({ timeout: 60_000 });
  await collect('Planner: Mortgage, refinancing');
  await tab.getByRole('button', { name: 'Run every month' }).click();
  await tab.getByRole('table', { name: 'By the years until it' }).waitFor({ timeout: 60_000 });
  await collect('Planner: Mortgage, refinancing in history');
}

/** The Planner's runs on the E2E data (its defaults ask for SPY and later data than it has). */
async function walkPlanner(page: Page, collect: Collect): Promise<void> {
  const planner = page.getByRole('region', { name: 'Planner', exact: true });
  const side = (name: string) => planner.getByRole('tab', { name }).click();
  /** Clicks the visible `name`, waits for its result's CSV button, collects. */
  const run = async (name: string, csv: string) => {
    await planner.getByRole('button', { name, exact: true }).filter({ visible: true }).click();
    await planner
      .getByRole('button', { name: `Download CSV: ${csv}` })
      .waitFor({ timeout: 60_000 });
    await collect(`Planner: ${name}, ${csv}`);
  };
  // The Equity tab's plan views (ES4, ES5): the walk over the views found the ESPP's.
  await side('Equity');
  const equity = planner.getByRole('tabpanel', { name: 'Equity' });
  for (const name of ['RSU', 'Together', 'Worlds', 'ESPP']) {
    await equity.getByRole('tab', { name, exact: true }).click();
    await collect(`Planner: Equity, ${name}`);
  }
  await walkHindsight(planner, collect);
  await side('Market');
  // XY16: the start from the real portfolio's dialog, with an account to pick (walkPortfolio
  // cleared its own: the page may hold that empty ledger for a minute, so it opens again).
  await seedLedger(page);
  try {
    const start = page.getByRole('dialog', { name: 'Start from my portfolio' });
    await expect(async () => {
      await page.keyboard.press('Escape');
      await planner
        .getByRole('button', { name: 'Start from my portfolio' })
        .filter({ visible: true })
        .click();
      await start.getByRole('checkbox', { name: 'Brokerage' }).waitFor({ timeout: 5_000 });
    }).toPass({ timeout: 90_000 });
    await collect('Planner: start from my portfolio');
    await page.keyboard.press('Escape');
  } finally {
    await clearLedger(page); // the e2e backend is shared
  }
  await planner.getByLabel('Ticker 1').fill('aapl');
  await planner.getByLabel('Convert dollar assets by the USD/ILS rate').uncheck();
  await run('Run', 'deposits');
  await side('Apartment');
  await planner.getByLabel('Value path', { exact: true }).selectOption('historical');
  await planner.getByLabel('Bank of Israel rate', { exact: true }).selectOption('historical');
  await run('Run', 'mortgage schedule');
  await side('Compare');
  await run('Compare', 'net worth');
  // CR2: every part of the constant rates, with the refinancing's and the surtax's own inputs.
  await planner.getByLabel('Difference against').waitFor({ timeout: 60_000 });
  for (const part of ['Apartment', 'Taxes', 'Account fees', 'Refinancing'])
    await planner
      .locator('summary')
      .filter({ hasText: new RegExp(`^${part}$`) })
      .filter({ visible: true })
      .click();
  await planner.getByLabel('Refinance the loan on the way').check();
  await planner.getByLabel('Surtax in the year of the sale').check();
  await planner.getByLabel('New loan rate').waitFor();
  await planner.getByLabel('Other income that year').waitFor();
  await collect('Planner: at constant rates');
  await planner.getByRole('button', { name: 'Reset to the plan' }).click();
  await run('Run history', 'history windows');
  await planner.getByLabel('Worlds').filter({ visible: true }).fill('60');
  await planner.getByLabel('Monthly net income ₪').fill('25000');
  await run('Simulate', 'simulation samples');
  await side('Withdraw');
  await planner.locator('summary', { hasText: 'The apartment' }).click();
  await planner.locator('summary', { hasText: 'History and simulated worlds' }).click();
  await planner.getByLabel('Starts on', { exact: true }).fill('15/01/2010');
  await planner.getByLabel('Starts on', { exact: true }).blur();
  await planner.getByLabel('Amount ₪ a month, net').fill('6000');
  await planner.getByLabel('Worlds', { exact: true }).filter({ visible: true }).fill('50');
  await run('Run', 'withdrawals');
  await run('Run history', 'withdrawal starts');
  await run('Simulate', 'withdrawal worlds');
  // TY10: the plan tracked, a balance put down, then deleted (the e2e backend is shared).
  await planner.getByRole('button', { name: 'Track this plan' }).click();
  const naming = page.getByRole('dialog', { name: 'Track this plan' });
  await naming.getByRole('textbox', { name: 'Name' }).fill('Guide walk');
  await naming.getByRole('button', { name: 'Track plan' }).click();
  const track = planner.getByRole('tabpanel', { name: 'Track' });
  await track.getByRole('spinbutton', { name: 'Month' }).fill('12');
  await track.getByRole('spinbutton', { name: 'Balance ₪' }).fill('1000000');
  await track.getByRole('button', { name: 'Save balance' }).click();
  await track.getByText('Lasts from today').waitFor({ timeout: 60_000 });
  await collect('Planner: a tracked plan');
  await track.getByRole('button', { name: 'Delete plan' }).click();
  await page.getByRole('button', { name: 'Delete Guide walk' }).click();
  await track.getByRole('button', { name: 'Go to Withdraw' }).click();

  // The fields other choices show, each choice put back after.
  const choose = async (label: string, value: string, back: string) => {
    await planner.getByLabel(label, { exact: true }).filter({ visible: true }).selectOption(value);
    await collect(`Planner: ${label} ${value}`);
    await planner.getByLabel(label, { exact: true }).filter({ visible: true }).selectOption(back);
  };
  await choose('The account grows by', 'assumed', 'mix');
  // Both phases (M6): the Market tab's deposits run again on every start and world.
  const source = planner.getByLabel('The account is', { exact: true });
  await source.selectOption('plan');
  const phases = planner.getByLabel('Run the deposit years in every realization');
  await phases.check();
  await collect('Planner: both phases');
  await phases.uncheck();
  await source.selectOption('capital');
  await choose('Withdrawal rule', 'percent', 'fixed');
  await choose('Withdrawal rule', 'target', 'fixed');
  await choose('Withdrawal rule', 'guardrails', 'fixed');
  await choose('Withdrawal rule', 'vpw', 'fixed');
  await choose('Withdrawal rule', 'dynamic', 'fixed');
  // A dated need's row (TY3), removed after.
  await planner.getByRole('button', { name: 'Add a need or money in' }).click();
  await collect('Planner: a dated need');
  await planner.getByRole('button', { name: 'Remove need 1' }).click();
  await choose('The worlds’ market', 'monte_carlo', 'bootstrap');
  const include = planner.getByLabel('Include an apartment I own');
  await include.check();
  await planner.getByLabel('The apartment is').selectOption('rent_out');
  await planner.getByLabel('Mortgage left ₪').fill('100000');
  await planner.getByLabel('Its sale').selectOption('on_date');
  await collect('Planner: an apartment with the withdrawals');
  await include.uncheck();
  await side('Compare');
  await choose('Simulation method', 'monte_carlo', 'bootstrap');
}
