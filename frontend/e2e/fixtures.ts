import AxeBuilder from '@axe-core/playwright';
import { expect, type Locator, type Page } from '@playwright/test';
/**
 * Reads the synthetic e2e fixtures (e2e/data) so the tests check the legend against the source
 * CSV rather than against hard-coded numbers (the golden model of the smoke test).
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { taxYear } from './ledgerSeed.ts';

const DATA = join(dirname(fileURLToPath(import.meta.url)), 'data');

export interface DailyRow {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  adjClose: number;
  volume: number;
}

export function dailyRows(file: string): DailyRow[] {
  const lines = readFileSync(join(DATA, 'daily', file), 'utf8')
    .trim()
    .split(/\r?\n/)
    .slice(1);
  return lines.map((line) => {
    const [date = '', open, high, low, close, adjClose, volume] = line.split(',');
    return {
      date,
      open: Number(open),
      high: Number(high),
      low: Number(low),
      close: Number(close),
      adjClose: Number(adjClose),
      volume: Number(volume),
    };
  });
}

/** One price column of an intraday fixture (`folder` is its base interval, e.g. '5m'), oldest
 *  first. */
export function intradayColumn(folder: string, file: string, column: 'open' | 'close'): number[] {
  const lines = readFileSync(join(DATA, folder, file), 'utf8')
    .trim()
    .split(/\r?\n/)
    .slice(1);
  const index = column === 'open' ? 1 : 4;
  return lines.map((line) => Number(line.split(',')[index]));
}

/** Dividend-adjusted OHLC of a row (the default ADJ mode): every price times adj_close / close. */
export function adjusted(row: DailyRow): Pick<DailyRow, 'open' | 'high' | 'low' | 'close'> {
  const k = row.adjClose / row.close;
  return { open: row.open * k, high: row.high * k, low: row.low * k, close: row.adjClose };
}

/** The legend's price format: fixed decimals with thousands separators. */
export function price(value: number, decimals = 2): string {
  return value.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/** A fraction as the app's `format(x, 'fraction', { signed })` writes it (UX4): 2 decimals,
 *  halfExpand, the true minus, '%' with no space. */
export function percentText(fraction: number, signed = true): string {
  const body = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    roundingMode: 'halfExpand',
    signDisplay: signed ? 'exceptZero' : 'negative',
  }).format(fraction * 100);
  return `${body.replace('-', '\u2212')}%`;
}

/** A 'YYYY-MM-DD' day as the app shows it: DD/MM/YYYY (ADR 0079). */
export function shown(day: string): string {
  return day.split('-').reverse().join('/');
}

/** The value, or a test failure when it is missing (instead of a non-null assertion). */
export function present<T>(value: T | undefined, what: string): T {
  if (value === undefined) throw new Error(`fixture has no ${what}`);
  return value;
}

/**
 * A clean start for every test: no saved layouts or watchlists on the (shared) e2e backend and
 * nothing in localStorage, so no test opens on another test's chart.
 */
/** Delete every account of the ledger (XY12), with its transactions and imports. */
export async function clearLedger(page: Page): Promise<void> {
  const accounts = (await (await page.request.get('/api/ledger/accounts')).json()) as {
    id: number;
  }[];
  for (const a of accounts) await page.request.delete(`/api/ledger/accounts/${String(a.id)}`);
  // XY14 and XY15: the targets and the carried loss belong to no account (a 404 when none).
  for (const d of ['holding', 'asset_type', 'sector', 'currency', 'account']) {
    await page.request.delete(`/api/ledger/targets/${d}`);
  }
  await page.request.delete('/api/ledger/carried-loss');
  // RM9: the theses and the user's own rules.
  const theses = (await (await page.request.get('/api/ledger/theses')).json()) as {
    symbols: { symbol: string; versions: unknown[] }[];
  };
  for (const { symbol, versions } of theses.symbols) {
    if (versions.length > 0) await page.request.delete(`/api/ledger/theses/${symbol}`);
  }
  for (const rule of ['weight', 'pace', 'held', 'back', 'thesis', 'fee', 'rise', 'fall']) {
    await page.request.put(`/api/ledger/rules/${rule}`, { data: { value: null } });
  }
  // RM10: the employer's shares and the goals.
  const { awards } = (await (await page.request.get('/api/ledger/employer')).json()) as {
    awards: { id: number }[];
  };
  for (const { id } of awards) await page.request.delete(`/api/ledger/awards/${String(id)}`);
  const { goals } = (await (await page.request.get('/api/ledger/goals')).json()) as {
    goals: { id: number }[];
  };
  for (const { id } of goals) await page.request.delete(`/api/ledger/goals/${String(id)}`);
  // DH4: what is typed in Net worth.
  const worth = (await (await page.request.post('/api/ledger/net-worth', { data: {} })).json()) as {
    assets: { id: number }[];
    loans: { id: number }[];
  };
  for (const { id } of worth.assets) await page.request.delete(`/api/ledger/assets/${String(id)}`);
  for (const { id } of worth.loans) await page.request.delete(`/api/ledger/loans/${String(id)}`);
  // RM3: the half-years marked as reported.
  for (const year of [taxYear() - 1, taxYear()]) {
    for (const half of [1, 2]) {
      await page.request.delete(`/api/ledger/advances/${String(year)}/${String(half)}`);
    }
  }
}

/** A test fails on anything the page's Content-Security-Policy blocks (DH1): the browser only
 *  writes it to the console, and a chart, a formula or a download would be missing in silence. */
export function failOnBlocked(page: Page): void {
  page.on('console', (message) => {
    if (message.text().includes('Content Security Policy'))
      throw new Error(message.text().replace(/base64,[^']*/, '…'));
  });
}

export async function freshStart(page: Page): Promise<void> {
  failOnBlocked(page);
  for (const kind of ['layouts', 'watchlists', 'templates', 'screens'] as const) {
    const response = await page.request.get(`/api/${kind}`);
    const docs = ((await response.json()) as Record<string, { name: string; revision: number }[]>)[
      kind
    ];
    for (const doc of docs ?? []) {
      if (doc.revision > 0) {
        await page.request.delete(
          `/api/${kind}/${encodeURIComponent(doc.name)}?revision=${String(doc.revision)}`,
        );
      }
    }
  }
  // The settings document (DEF0) is shared by every test's browser: back to never saved.
  const settings = (await (await page.request.get('/api/settings')).json()) as { revision: number };
  if (settings.revision > 0) {
    await page.request.delete(`/api/settings?revision=${String(settings.revision)}`);
  }
  // The notification centre (UT4) is shared too: empty.
  await page.request.delete('/api/inbox');
  // What was marked as checked (DC1): nothing.
  const marks = (await (await page.request.get('/api/marks')).json()) as { id: string }[];
  for (const { id } of marks)
    await page.request.patch('/api/marks', { data: { id, result: null, note: '' } });
  // The real portfolio's ledger (XY12) is shared too: no account.
  await clearLedger(page);
  await page.goto('/');
  await page.evaluate(() => {
    localStorage.clear();
  });
  await page.reload();
  // The page is loaded before it listens to keys, and one pressed in between is lost. The backend's
  // badge is asked for by the same render's effects, so its answer means the shortcuts are on.
  await page
    .locator('[role="status"][data-state]:not([data-state="pending"])')
    .waitFor({ state: 'attached' });
}

/**
 * Moves the pointer over a chart and waits until what follows its crosshair is drawn. That comes a
 * frame after the pointer: read at once, it may still be of the bar before.
 */
export async function crosshairTo(page: Page, x: number, y: number): Promise<void> {
  await page.mouse.move(x, y);
  await page.evaluate(
    () =>
      new Promise((drawn) => {
        requestAnimationFrame(() => requestAnimationFrame(drawn));
      }),
  );
}

/**
 * Reload once a closed overlay's history entry is taken back: closing a dialog runs
 * `history.back()` (UX9, ADR 0112), and a reload during that traversal is aborted. An overlay
 * still open (an Agents side panel) keeps its entry: after a short wait the reload goes anyway.
 */
export async function reload(page: Page): Promise<void> {
  await page
    .waitForFunction(
      () => {
        const state: unknown = history.state;
        return !(
          typeof state === 'object' &&
          state !== null &&
          'open' in state &&
          Array.isArray(state.open) &&
          state.open.length > 0
        );
      },
      undefined,
      { timeout: 2000 },
    )
    .catch(() => undefined);
  await page.reload();
}

/** Removes the drawings another test may have left on `symbol`. */
export async function clearDrawings(page: Page, symbol = 'AAPL'): Promise<void> {
  const saved = await page.request.get(`/api/drawings/${symbol}`);
  const { revision, drawings } = (await saved.json()) as { revision: number; drawings: unknown[] };
  if (drawings.length === 0) return;
  const cleared = await page.request.put(`/api/drawings/${symbol}`, {
    data: { revision, drawings: [] },
  });
  if (!cleared.ok())
    throw new Error(`could not clear the drawings of ${symbol}: ${cleared.status()}`);
}

/** Opens the details folded under an analysis panel's verdict card (G2), once it has loaded. */
export async function openDetails(page: Page): Promise<void> {
  await page.locator('summary', { hasText: 'Details' }).click({ timeout: 30_000 });
}

/**
 * axe-core (WCAG 2.1 A and AA) on the screen as it is. Two allowances, each a pattern axe cannot
 * see through:
 * - label-content-name-mismatch on an abbreviation: the interval and range buttons show "1h", "D",
 *   "5D", "min" and are named in words ("1 hour", "1 day"); a screen reader says the words, and the
 *   tooltip shows them to the eye.
 * - scrollable-region-focusable on a search list: its options are reached with the arrow keys from
 *   the combobox (aria-activedescendant), which scrolls the active one into view.
 */
export async function expectAccessible(page: Page, screen: string): Promise<void> {
  // A hover tooltip covers what is under it, which axe would report as low contrast.
  await page.mouse.move(1, 899);
  await page.waitForTimeout(300); // the tooltip's fade-out
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  const found: string[] = [];
  for (const v of violations) {
    for (const n of v.nodes) {
      const target = n.target.join(' ');
      if (!(await allowed(page, v.id, target))) found.push(`${v.id}: ${target}`);
    }
  }
  expect(found, screen).toEqual([]);
}

function allowed(page: Page, rule: string, selector: string): Promise<boolean> {
  return page.locator(selector).evaluate((el, id) => {
    if (id === 'label-content-name-mismatch') {
      // Without the aria-hidden tooltip and the ▾ of a menu: three characters at most.
      const copy = el.cloneNode(true) as Element;
      for (const hidden of copy.querySelectorAll('[aria-hidden="true"]')) hidden.remove();
      return copy.textContent.replace('▾', '').trim().length <= 3;
    }
    if (id === 'scrollable-region-focusable') {
      if (document.documentElement.hasAttribute('data-phone')) return true; // a finger scrolls it
      const list = el.querySelector('[role="listbox"]');
      return list !== null && document.querySelector(`[aria-controls="${list.id}"]`) !== null;
    }
    return false;
  }, rule);
}

/** Claude switched on, as a backend with a key answers (the e2e backend has none): the Claude
 *  controls show, and each test stubs the calls it makes. */
export async function claudeOn(page: Page): Promise<void> {
  await page.route('**/api/assistant', (route) =>
    route.fulfill({
      json: { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Claude Opus 5.5' }] },
    }),
  );
}

const RAIL_PAGES = ['Calendar', 'Screener', 'Watch board', 'Portfolio'];

/**
 * Opens a side-panel tab or a page by its name ('Risk', 'Screener'): its rail button when it is
 * pinned, otherwise its item under More tabs (UT2, ADR 0182).
 */
export async function openTab(page: Page, title: string): Promise<void> {
  const rail = page.getByRole('toolbar', { name: 'Sidebar widgets' });
  const isPage = RAIL_PAGES.includes(title);
  const button = rail.getByRole('button', {
    name: `${isPage ? 'Open' : 'Show'} ${title.toLowerCase()}`,
    exact: true,
  });
  if ((await button.count()) > 0) {
    await button.click();
  } else {
    await rail.getByRole('button', { name: 'More tabs' }).click();
    await page
      .getByRole('menu', { name: 'More tabs' })
      .getByRole(isPage ? 'menuitem' : 'menuitemcheckbox', { name: title, exact: true })
      .click();
  }
  // A tab's code loads with its first opening (ADR 0207): a spec that counts its controls waits.
  await expect(page.locator('[data-chunk]')).toHaveCount(0);
}

/** Open the learn page that `query` finds first. Enter does nothing until the list is in. */
export async function openLearnPage(page: Page, query: string) {
  await page.getByRole('button', { name: 'Learn pages' }).click();
  await page.keyboard.type(query);
  await expect(
    page.getByRole('listbox', { name: 'Learn pages' }).getByRole('option').first(),
  ).toBeVisible();
  await page.keyboard.press('Enter');
}

/** A block of a rule's schematic (LK12), by its own text. */
export const block = (drawing: Locator, text: string) =>
  drawing
    .locator('[data-block]')
    .filter({ has: drawing.page().locator(`title:text-is("${text}")`) });

/** No table of `area` is cut at its right (BT0): the Strategy tab is half the page at these widths. */
export async function expectUncut(page: Page, area: Locator): Promise<void> {
  for (const width of [1440, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const table of await area.getByRole('table').all()) {
      const cut = await table.evaluate((el) => {
        const own = el.parentElement ?? el;
        return el.getBoundingClientRect().right - own.getBoundingClientRect().right;
      });
      const name = (await table.getAttribute('aria-label')) ?? 'a table';
      expect(cut, `${name} at ${String(width)}`).toBeLessThan(1);
    }
  }
}
