import { expect, test, type Page } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { block, crosshairTo, freshStart, openLearnPage, openTab } from './fixtures.ts';
import { foldOf, GATE, LANES } from './guideWalk.ts';
import { lineOf, pullArrow, watchMachine } from './machines.ts';

/**
 * Phase LK's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos LK` records it.
 */

test.afterEach(saveDemo);

async function addIndicator(page: Page, query: string, name: string) {
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('/');
  const dialog = page.getByRole('dialog', { name: 'Indicators' });
  await page.keyboard.type(query);
  await expect(dialog.getByRole('option').first()).toContainText(name);
  await page.keyboard.press('Enter');
  await expect(dialog).toBeHidden();
  await page.mouse.move(0, 0);
}

const pane = (page: Page, name: string) => page.getByRole('list', { name: `${name} pane` });

async function legendNumber(page: Page, name: string, output: string): Promise<number> {
  const value = pane(page, name).locator(`[data-output="${output}"]`);
  await expect(value).toHaveText(/\d/);
  return Number(((await value.textContent()) ?? '').replace('−', '-'));
}

test('money flow: A/D, CMF, Chaikin Oscillator, Force Index and Klinger (LK1)', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');

  await demoStep(
    page,
    '1704',
    'Chaikin Money Flow: a share of the volume, from −1 to +1',
    async () => {
      await addIndicator(page, 'chaikin money', 'Chaikin Money Flow');
      const value = await legendNumber(page, 'CMF 20', 'cmf');
      expect(value).toBeGreaterThanOrEqual(-1);
      expect(value).toBeLessThanOrEqual(1);
    },
  );

  await demoStep(
    page,
    '1705',
    'A/D, Chaikin Oscillator, Elder Force Index and Klinger, each in its pane in volume units',
    async () => {
      await addIndicator(page, 'accumulation', 'Accumulation/Distribution');
      await expect(pane(page, 'A/D').locator('[data-output="ad"]')).toHaveText(/\d[KMB]$/);
      await addIndicator(page, 'chaikin osc', 'Chaikin Oscillator');
      await expect(pane(page, 'Chaikin Osc 3 10')).toBeVisible();
      await addIndicator(page, 'force', 'Elder Force Index');
      await expect(pane(page, 'EFI 13')).toBeVisible();
      await addIndicator(page, 'klinger', 'Klinger Oscillator');
      const klinger = pane(page, 'KVO 34 55 13');
      await expect(klinger.locator('[data-output="kvo"]')).toHaveText(/\d/);
      await expect(klinger.locator('[data-output="signal"]')).toHaveText(/\d/);
    },
  );
});

test('squeeze and trend quality: Squeeze, Choppiness, Vortex and Efficiency Ratio (LK2)', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');

  await demoStep(
    page,
    '1708',
    'Squeeze Momentum: the momentum histogram and the state, 1 on, 0 mixed, −1 off',
    async () => {
      await addIndicator(page, 'squeeze', 'Squeeze Momentum');
      const squeeze = pane(page, 'SQZ 20 2 20 1.5');
      await expect(squeeze.locator('[data-output="momentum"]')).toHaveText(/\d/);
      expect([-1, 0, 1]).toContain(await legendNumber(page, 'SQZ 20 2 20 1.5', 'state'));
    },
  );

  await demoStep(
    page,
    '1709',
    'Choppiness Index, Vortex and Efficiency Ratio, each in its pane',
    async () => {
      await addIndicator(page, 'choppiness', 'Choppiness Index');
      expect(await legendNumber(page, 'CHOP 14', 'chop')).toBeGreaterThanOrEqual(0);
      await addIndicator(page, 'vortex', 'Vortex Indicator');
      expect(await legendNumber(page, 'VI 14', 'plus')).toBeGreaterThanOrEqual(0);
      expect(await legendNumber(page, 'VI 14', 'minus')).toBeGreaterThanOrEqual(0);
      await addIndicator(page, 'efficiency', 'Efficiency Ratio');
      const er = await legendNumber(page, 'ER 10', 'er');
      expect(er).toBeGreaterThanOrEqual(0);
      expect(er).toBeLessThanOrEqual(1);
    },
  );
});

test('classic momentum: Stochastic RSI, CMO, Ultimate, TRIX, KST, Coppock, Chandelier Exit (LK3)', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');

  await demoStep(
    page,
    '1712',
    'Stochastic RSI, Chande MO, Ultimate Oscillator, TRIX, KST and Coppock, each in its pane',
    async () => {
      await addIndicator(page, 'stochastic rsi', 'Stochastic RSI');
      const k = await legendNumber(page, 'Stoch RSI 3 3 14 14', 'k');
      expect(k).toBeGreaterThanOrEqual(0);
      expect(k).toBeLessThanOrEqual(100);
      await addIndicator(page, 'chande momentum', 'Chande Momentum Oscillator');
      const cmo = await legendNumber(page, 'ChandeMO 9', 'cmo');
      expect(Math.abs(cmo)).toBeLessThanOrEqual(100);
      await addIndicator(page, 'ultimate', 'Ultimate Oscillator');
      const uo = await legendNumber(page, 'UO 7 14 28', 'uo');
      expect(uo).toBeGreaterThanOrEqual(0);
      expect(uo).toBeLessThanOrEqual(100);
      await addIndicator(page, 'trix', 'TRIX');
      await expect(pane(page, 'TRIX 18').locator('[data-output="trix"]')).toHaveText(/\d/);
      await addIndicator(page, 'know sure', 'Know Sure Thing');
      await expect(pane(page, 'KST 10 15 20 30 10 10 10 15 9')).toBeVisible();
      await addIndicator(page, 'coppock', 'Coppock Curve');
      await expect(pane(page, 'Coppock 10 14 11').locator('[data-output="coppock"]')).toHaveText(
        /\d/,
      );
    },
  );

  await demoStep(
    page,
    '1713',
    'Chandelier Exit on the price: a trailing stop and its direction, 1 long or −1 short',
    async () => {
      await addIndicator(page, 'chandelier', 'Chandelier Exit');
      const row = page
        .getByRole('list', { name: 'Indicators on the chart' })
        .getByRole('listitem')
        .filter({ hasText: 'CE 22 3' });
      const direction = row.locator('[data-output="direction"]');
      await expect(direction).toHaveText(/\d/);
      const side = Number(((await direction.textContent()) ?? '').replace('−', '-'));
      expect([-1, 1]).toContain(side);
      await expect(row.locator(`[data-output="${side === 1 ? 'long' : 'short'}"]`)).toHaveText(
        /\d/,
      );
    },
  );
});

test('rolling statistics: skewness, kurtosis, autocorrelation, VoV, Sharpe and drawdown (LK4)', async ({
  page,
}) => {
  await freshStart(page);
  await expect(page.getByLabel('Price legend')).toContainText('Apple Inc. · 1D · NASDAQ');

  await demoStep(
    page,
    '1716',
    'Skewness and kurtosis of the last 63 returns, and the volatility of the volatility in %',
    async () => {
      await addIndicator(page, 'skewness', 'Rolling Skewness');
      expect(Math.abs(await legendNumber(page, 'Skew 63', 'skew'))).toBeLessThan(8);
      await addIndicator(page, 'kurtosis', 'Rolling Kurtosis');
      expect(await legendNumber(page, 'Kurt 63', 'kurtosis')).toBeLessThanOrEqual(63);
      await addIndicator(page, 'volatility of vol', 'Volatility of Volatility');
      expect(await legendNumber(page, 'VoV 21 63', 'vov')).toBeGreaterThan(0);
    },
  );

  await demoStep(
    page,
    '1717',
    'Autocorrelation inside its ±0.25 noise band, the rolling Sharpe, and the drawdown in %',
    async () => {
      await addIndicator(page, 'autocorrelation', 'Rolling Autocorrelation');
      expect(Math.abs(await legendNumber(page, 'AC1 63', 'autocorr'))).toBeLessThanOrEqual(1);
      expect(await legendNumber(page, 'AC1 63', 'upper')).toBe(0.25);
      expect(await legendNumber(page, 'AC1 63', 'lower')).toBe(-0.25);
      await addIndicator(page, 'sharpe', 'Rolling Sharpe Ratio');
      await legendNumber(page, 'Sharpe 63 0', 'sharpe');
      await addIndicator(page, 'drawdown', 'Drawdown from the Peak');
      const drawdown = await legendNumber(page, 'DD 252', 'drawdown');
      expect(drawdown).toBeLessThanOrEqual(0);
      expect(drawdown).toBeGreaterThan(-100);
    },
  );
});

test('demo LK5: rotation of a watchlist, and on the chart', async ({ page }) => {
  await freshStart(page);
  await demoStep(
    page,
    '1720',
    "Your watchlist on the rotation map against SPY, then in each symbol's own moves",
    async () => {
      await page.getByRole('button', { name: 'Sectors', exact: true }).click();
      const research = page.getByRole('region', { name: 'Sectors', exact: true });
      await research.getByRole('tab', { name: 'Rotation' }).click();
      await research.getByRole('combobox', { name: 'Set' }).selectOption({ label: 'Default' });
      const rows = research.getByRole('table', { name: 'Rotation by symbol' });
      const quadrants = rows.locator('tbody td:last-child');
      await expect(rows.getByRole('row', { name: /^AAPL/ })).toContainText(
        /Leading|Weakening|Lagging|Improving/,
      );
      const before = await quadrants.allTextContents();
      await research.getByRole('checkbox', { name: "In each symbol's own moves" }).check();
      await expect(research.getByText(/typical one-day moves/)).toBeVisible();
      expect(await quadrants.allTextContents()).toEqual(before);
      await research.getByRole('button', { name: 'Play' }).click();
      await expect(research.getByRole('button', { name: 'Pause' })).toBeVisible();
    },
  );
  await demoStep(
    page,
    '1721',
    'The same two numbers on the chart, with the quadrant as 1 to 4 in the legend',
    async () => {
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
      await addIndicator(page, 'rotation', 'Rotation');
      const strength = await legendNumber(page, 'Rotation 63 21', 'strength');
      const momentum = await legendNumber(page, 'Rotation 63 21', 'momentum');
      const quadrant = await legendNumber(page, 'Rotation 63 21', 'quadrant');
      expect(quadrant).toBe(strength >= 100 ? (momentum >= 100 ? 1 : 2) : momentum >= 100 ? 4 : 3);
    },
  );
});

test('demo LK6: time and order in an expression', async ({ page }) => {
  const sequence = 'rsi(14) < 45 then cross_above(close, sma(20)) within 10';
  await freshStart(page);
  await demoStep(
    page,
    '1726',
    'RSI under 45, and then the close crosses its SMA 20 within 10 bars: 1 on the bars it is true',
    async () => {
      await addIndicator(page, 'expression', 'Expression');
      const legend = pane(page, 'Expr');
      await legend.getByRole('button', { name: /^Edit settings: Expr/ }).click();
      const input = page.getByRole('textbox', { name: 'Expression', exact: true });
      await input.fill('rsi(14) < 45 then cross_above(close, sma(20))');
      await expect(page.getByText(/expected 'within' and a number of bars/)).toBeVisible();
      await input.fill(sequence);
      await expect(page.getByText(/True or false/)).toBeVisible();
      await input.press('Tab');
      await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
      // The default expression's value stays in the legend until the sequence is computed.
      await expect
        .poll(() => legendNumber(page, 'Expr rsi(14) < 45 then cross…', 'value'))
        .toBeLessThanOrEqual(1);
      expect([0, 1]).toContain(await legendNumber(page, 'Expr rsi(14) < 45 then cross…', 'value'));
    },
  );
  await demoStep(
    page,
    '1727',
    'The screener: RSI under 45 within 20 bars, and above the SMA 50 on at least 5 of the last 20',
    async () => {
      await openTab(page, 'Screener');
      const screener = page.getByRole('region', { name: 'Screener' });
      await screener.getByRole('combobox', { name: 'Row 1.1: left' }).selectOption('an expression');
      await screener
        .getByRole('textbox', { name: 'Row 1.1: left expression' })
        .fill('within(rsi(14) < 45, 20) and count(close > sma(50), 20) >= 5');
      await expect(screener.getByText(/True or false/)).toBeVisible();
      await screener.getByRole('button', { name: 'Run screen' }).click();
      await expect(screener.getByRole('table', { name: 'Screen results' })).toBeVisible();
    },
  );
});

// The e2e backend is shared: the specs after this one, and a retry, see no watcher of these.
const MADE = new Set([LANES.title, 'Held 5', 'Dip', 'Turn', 'Late turn']);
test.afterEach(async ({ page }) => {
  const { alerts } = (await (await page.request.get('/api/alerts')).json()) as {
    alerts: { id: string; title: string }[];
  };
  for (const { id } of alerts.filter((a) => MADE.has(a.title)))
    await page.request.delete(`/api/alerts/${id}`);
});

test('demo LK7: gates, a band and a rule that held', async ({ page }) => {
  await freshStart(page);
  await demoStep(
    page,
    '1737',
    'A score of three conditions with weights 2, 1 and 0.5, drawn as a number under the chart',
    async () => {
      await addIndicator(page, 'expression', 'Expression');
      const legend = pane(page, 'Expr');
      await legend.getByRole('button', { name: /^Edit settings: Expr/ }).click();
      const input = page.getByRole('textbox', { name: 'Expression', exact: true });
      await input.fill('score(rsi(14) < 50, 2, close > sma(200), 1, rising(volume, 3), 0.5)');
      await expect(page.getByText(/A number/)).toBeVisible();
      await input.press('Tab');
      await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
      // One of the eight sums the weights can make.
      await expect
        .poll(async () =>
          [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5].includes(
            await legendNumber(page, 'Expr score(rsi(14) < 50, 2, …', 'value'),
          ),
        )
        .toBe(true);
    },
  );
  await demoStep(
    page,
    '1738',
    'The screener: at least 2 of 3 rows, one of them RSI under 60 until it is over 75',
    async () => {
      await openTab(page, 'Screener');
      const screener = page.getByRole('region', { name: 'Screener' });
      await screener.getByRole('button', { name: 'Add row' }).click();
      await screener.getByRole('button', { name: 'Add row' }).click();
      await screener
        .getByRole('combobox', { name: 'Group 1 operator' })
        .selectOption('at least so many of these');
      await expect(screener.getByRole('spinbutton', { name: 'Group 1 at least' })).toHaveValue('2');
      const row = screener.getByRole('group', { name: 'Row 1.1' });
      await row.getByRole('combobox', { name: 'Row 1.1: left' }).selectOption('RSI · RSI');
      await row.getByRole('combobox', { name: 'Row 1.1: operator' }).selectOption('<');
      await row.getByRole('spinbutton', { name: 'Value' }).fill('60');
      await row.getByRole('spinbutton', { name: 'Value' }).press('Tab');
      await row.getByRole('checkbox', { name: 'Row 1.1: stays true until' }).check();
      await expect(row.getByRole('spinbutton', { name: 'Row 1.1: until value' })).toHaveValue('66');
      await row.getByRole('spinbutton', { name: 'Row 1.1: until value' }).fill('75');
      await row.getByRole('spinbutton', { name: 'Row 1.1: until value' }).press('Tab');
      await screener.getByRole('button', { name: 'Run screen' }).click();
      await expect(screener.getByRole('table', { name: 'Screen results' })).toBeVisible();
    },
  );
  await demoStep(
    page,
    '1739',
    'A watcher that fires once its rule held for 5 bars: the board counts the bars still needed',
    async () => {
      await page.getByRole('button', { name: 'Chart', exact: true }).click();
      await openTab(page, 'Alerts');
      await page.getByRole('tab', { name: 'Watchers' }).click();
      await page.getByRole('button', { name: 'Create watcher' }).first().click();
      const dialog = page.getByRole('dialog', { name: 'Create watcher' });
      await dialog.getByRole('textbox', { name: 'Watcher name' }).fill('Held 5');
      await dialog.getByRole('spinbutton', { name: 'Held for (bars)' }).fill('5');
      await dialog.getByRole('button', { name: 'Create watcher' }).click();
      await expect(page.getByText(/Created watcher: Held 5/)).toBeVisible();
      await page.keyboard.press('Alt+Shift+8');
      const board = page.getByRole('region', { name: 'Watch board rows' });
      const held = board.getByRole('row').filter({ hasText: 'Held 5' });
      await expect(held).toContainText('true now, held after 4 more bars');
    },
  );
});

test('demo LK8: what is missing to fire', async ({ page }) => {
  await freshStart(page);
  const dip = 'at_least(2, rsi(14) < 10, close > 2 * sma(200), volume > 0)';
  const turn = 'rsi(14) < 10 then close > sma(20) within 5';
  for (const [title, expr] of [
    ['Dip', dip],
    ['Turn', turn],
  ] as const) {
    const filters = { groups: [{ op: 'and', rows: [{ left: { expr } }] }] };
    const made = await page.request.post('/api/alerts', {
      data: { symbol: 'AAPL', title, trigger: 'every', rule: { kind: 'watcher', filters } },
    });
    expect(made.ok()).toBe(true);
  }
  const board = page.getByRole('region', { name: 'Watch board', exact: true });
  const row = (title: string) =>
    board
      .getByRole('region', { name: 'Watch board rows' })
      .getByRole('row')
      .filter({ hasText: title });
  await demoStep(
    page,
    '1754',
    'The Watch board: the condition that blocks each watcher, its distance in its own units and σ',
    async () => {
      await page.keyboard.press('Alt+Shift+8');
      // 2 of 3, one holds: the nearer of the other two blocks.
      await expect(row('Dip')).toContainText(
        /(rsi\(14\) < 10 \([\d.]+\)|close > 2 \* sma\(200\)).*σ/,
      );
      // A sequence has no distance: how far along it is.
      await expect(row('Turn')).toContainText(/then close > sma\(20\).*[01] of 2 steps/);
    },
  );
  await demoStep(
    page,
    '1755',
    'Its row opened: the expression, how many of its parts hold, each distance, and which blocks',
    async () => {
      await row('Dip').getByRole('button', { name: 'Not met' }).click();
      const parts = board.getByRole('table', { name: 'Conditions' }).getByRole('row');
      await expect(parts).toHaveCount(5);
      await expect(parts.nth(1)).toContainText(`${dip}12No`);
      await expect(parts.nth(4)).toContainText('volume > 0');
      await expect(parts.filter({ hasText: 'Blocks' })).toHaveCount(1);
    },
  );
});

test('demo LK9: the logic analyzer', async ({ page }) => {
  await freshStart(page);
  const made = await page.request.post('/api/alerts', { data: LANES });
  expect(made.ok()).toBe(true);
  const lanes = page.getByRole('region', { name: 'Logic analyzer' });
  const lane = lanes.locator('[data-lane]');
  await demoStep(
    page,
    '1763',
    'From the Watch board: a lane per condition under the chart, and why the rule did not fire',
    async () => {
      await page.keyboard.press('Alt+Shift+8');
      await page.getByRole('button', { name: `Logic analyzer: ${LANES.title} on AAPL` }).click();
      await expect(lane).toHaveCount(6);
      await foldOf(lanes, GATE).click();
      await expect(lane).toHaveCount(9);
      // Along the bars until one where the rule became true and stayed quiet.
      const mark = lanes.locator('[data-mark]');
      const chart = await page.getByTestId('chart-canvas').boundingBox();
      if (chart === null) throw new Error('no chart');
      const why = async () => ((await mark.count()) > 0 ? await mark.textContent() : '') ?? '';
      let x = chart.width - 90;
      while (x > chart.width / 2 && !(await why()).includes('Not fired')) {
        x -= 5;
        await crosshairTo(page, chart.x + x, chart.y + 100);
      }
      await expect(mark).toHaveText(/× Not fired: re-arm, [12] of 3 false bars in a row/);
    },
  );
  await demoStep(
    page,
    '1764',
    'The same rule on MSFT, where it would have fired; on weekly bars, a button back to its own',
    async () => {
      await page.locator('tr[data-symbol="MSFT"]').click();
      await expect(page.getByLabel('Price legend')).toContainText('Microsoft');
      await expect(lane).toHaveCount(9);
      await page.getByRole('button', { name: '1 week' }).click();
      await expect(lanes).toContainText('It reads 1D bars; this chart shows 1W.');
      await lanes.getByRole('button', { name: 'Show 1D bars' }).click();
      await expect(lane).toHaveCount(9);
    },
  );
});

test('demo LK9b: the lanes as waveforms, named, coloured and as a bus', async ({ page }) => {
  await freshStart(page);
  const made = await page.request.post('/api/alerts', { data: LANES });
  expect(made.ok()).toBe(true);
  const lanes = page.getByRole('region', { name: 'Logic analyzer' });
  const lane = lanes.locator('[data-lane]');
  const editor = page.getByRole('dialog', { name: /^Edit lane: / });
  await demoStep(
    page,
    '1783',
    'Each condition is a line between 0 and 1; a click on its square names and colors a group',
    async () => {
      await page.keyboard.press('Alt+Shift+8');
      await page.getByRole('button', { name: `Logic analyzer: ${LANES.title} on AAPL` }).click();
      await expect(lane).toHaveCount(6);
      await lanes.getByRole('button', { name: 'Edit lane: any of' }).click();
      await editor.getByLabel('Name').fill('Dip');
      await editor.getByLabel('Color').fill('#ff9800');
      await page.keyboard.press('Escape');
      await expect(foldOf(lanes, 'Dip')).toBeVisible();
    },
  );
  await demoStep(
    page,
    '1784',
    'Its two conditions as one bus: their bits side by side, then how many are true, then split',
    async () => {
      const state = (k: number) => lane.nth(k).locator('[data-state]').textContent();
      const bits = `${(await state(2)) ?? ''}${(await state(3)) ?? ''}`;
      await lanes.getByRole('button', { name: /^Edit lane: RSI 14/ }).click();
      await editor.getByRole('checkbox', { name: /^Price > SMA 20/ }).check();
      await expect(lane).toHaveCount(5);
      expect(await state(1)).toBe(bits);
      await editor.getByLabel('Value as').selectOption('Count (2/3)');
      const ones = bits.replaceAll('0', '').length;
      expect(await state(1)).toBe(`${String(ones)}/2`);
      await editor.getByRole('button', { name: 'Split the bus' }).click();
      await expect(lane).toHaveCount(6);
    },
  );
});

test('demo LK10: the phase plane', async ({ page }) => {
  await freshStart(page);
  const made = await page.request.post('/api/alerts', { data: LANES });
  expect(made.ok()).toBe(true);
  const side = page.locator('#side-panel');
  const region = side.locator('[data-region] rect');
  await demoStep(
    page,
    '1800',
    'From the Watch board: two numbers of the rule, where it is true, and the last 30 bars',
    async () => {
      await page.keyboard.press('Alt+Shift+8');
      await page.getByRole('button', { name: `Phase plane: ${LANES.title} on AAPL` }).click();
      await expect(side.getByLabel('Show').locator('option:checked')).toHaveText(LANES.title);
      await expect(side.locator('[data-points] circle')).toHaveCount(250);
      await expect(side.locator('[data-trail] line')).toHaveCount(30);
      await expect(region).not.toHaveCount(0);
    },
  );
  await demoStep(
    page,
    '1801',
    'The condition off the axes is held as on the last bar; put on an axis, it is a line',
    async () => {
      const held = side.getByRole('list', { name: 'Held as on the last bar' });
      await expect(held.getByRole('listitem')).toHaveCount(1);
      await expect(held).toContainText('close > open');
      await side.getByRole('combobox', { name: 'Up' }).selectOption('Price vs open');
      await expect(side.getByRole('img', { name: /Price vs open up/ })).toBeVisible();
      await expect(held).toContainText('Price > SMA 20');
      await expect(held).not.toContainText('close > open');
    },
  );
  await demoStep(
    page,
    '1802',
    'Any two numbers: RSI and ADX from the list, then a condition of your own to shade',
    async () => {
      await side.getByLabel('Show').selectOption('Any two numbers');
      await expect(
        side.getByRole('img', { name: /^rsi\(14\) across, adx\(14\) up/ }),
      ).toBeVisible();
      await expect(region).toHaveCount(1);
      const where = side.getByLabel('True where (optional)', { exact: true });
      await where.fill('rsi(14) < 40 or adx(14) > 30');
      await where.press('Tab');
      await expect(region).toHaveCount(2);
      await side.getByLabel('Trail').selectOption('120 bars');
      await expect(side.locator('[data-trail] line')).toHaveCount(120);
    },
  );
});

test('demo LK11: a memory, a trailing line and a range', async ({ page }) => {
  await freshStart(page);
  const input = page.getByRole('textbox', { name: 'Expression', exact: true });
  const typed = async (text: string, kind: RegExp) => {
    await input.fill(text);
    await expect(page.getByText(kind)).toBeVisible();
    await input.press('Tab');
    await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  };
  await demoStep(
    page,
    '1822',
    'A latch: on over the SMA 20, off only 3% under it; on a bar with both, the text says who wins',
    async () => {
      await addIndicator(page, 'expression', 'Expression');
      const legend = pane(page, 'Expr');
      await legend.getByRole('button', { name: /^Edit settings: Expr/ }).click();
      await input.fill('latch(close > sma(20), close < 0.97 * sma(20), "both")');
      await expect(page.getByText(/who wins on one bar: "reset", "set", "toggle"/)).toBeVisible();
      await typed('latch(close > sma(20), close < 0.97 * sma(20))', /True or false/);
      await expect
        .poll(() => legendNumber(page, 'Expr latch(close > sma(20), …', 'value'))
        .toBeLessThanOrEqual(1);
      expect([0, 1]).toContain(await legendNumber(page, 'Expr latch(close > sma(20), …', 'value'));
    },
  );
  await demoStep(
    page,
    '1823',
    'On the price: 5% under the highest high since the close last went over its SMA 50',
    async () => {
      await addIndicator(page, 'expression (on price)', 'Expression (on price)');
      const line = page.getByRole('button', { name: /^Edit settings: Expr/ }).first();
      await line.click();
      await typed('0.95 * highest_since(rose(close > sma(50)), high)', /A number, from 150 bars/);
      await expect(page.getByRole('button', { name: /^Edit settings: Expr 0\.95/ })).toBeVisible();
    },
  );
  await demoStep(
    page,
    '1824',
    'A step that comes 10 to 20 bars after the first: the Watch board says in how many bars it can',
    async () => {
      const expr = 'rose(close > sma(20)) then rsi(14) < 10 within 10 to 20 while volume > 0';
      const filters = { groups: [{ op: 'and', rows: [{ left: { expr } }] }] };
      const made = await page.request.post('/api/alerts', {
        data: {
          symbol: 'AAPL',
          title: 'Late turn',
          trigger: 'every',
          rule: { kind: 'watcher', filters },
        },
      });
      expect(made.ok()).toBe(true);
      await page.keyboard.press('Alt+Shift+8');
      await expect(
        page
          .getByRole('region', { name: 'Watch board rows' })
          .getByRole('row')
          .filter({ hasText: 'Late turn' }),
      ).toContainText('1 of 2 steps, the next in 4 to 14 bars');
    },
  );
});

test('the gate schematic: a watcher and an expression as gates and wires (LK12)', async ({
  page,
}) => {
  await freshStart(page);
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  const side = page.locator('#side-panel');
  const block = (text: string) => side.locator('[data-block]').filter({ hasText: text });
  try {
    await demoStep(
      page,
      '1843',
      'A watcher from the Watch board as gates: an OR, an at least 2 of 3 and the AND of the rule',
      async () => {
        await page.keyboard.press('Alt+Shift+8');
        await page.getByRole('button', { name: `Schematic: ${LANES.title} on AAPL` }).click();
        await expect(side.getByRole('group', { name: 'Schematic on AAPL' })).toBeVisible();
        await expect(side.locator('[data-block]')).toHaveCount(15);
        await expect(side).toContainText('20/11/2026');
      },
    );
    await demoStep(
      page,
      '1844',
      'The values follow the crosshair; a click on a block marks its part of the text',
      async () => {
        const box = await page.getByTestId('chart-canvas').boundingBox();
        if (box === null) throw new Error('no chart');
        await page.mouse.move(box.x + 0.4 * box.width, box.y + 200, { steps: 8 });
        await expect(side).not.toContainText('20/11/2026');
        await block('at least 2 of 3').click();
        await expect(side.getByRole('list', { name: 'The rule’s text' })).toContainText(
          'at_least(2,',
        );
        await expect(side.locator('mark').first()).toHaveText('at_least(2, ');
      },
    );
  } finally {
    await page.request.delete(`/api/alerts/${made.id}`);
  }
  await demoStep(
    page,
    '1845',
    'The full editor draws the text while it is written: a latch with its S, R and Q',
    async () => {
      await addIndicator(page, 'expression', 'Expression');
      await pane(page, 'Expr')
        .getByRole('button', { name: /^Edit settings: Expr/ })
        .click();
      await page.getByRole('button', { name: 'Edit Expression' }).click();
      const dialog = page.getByRole('dialog', { name: 'Expression', exact: true });
      await dialog
        .getByRole('textbox', { name: 'Expression text' })
        .fill('latch(rsi(14) < 30, rsi(14) > 60) and close > sma(20)');
      const drawing = dialog.getByRole('group', { name: 'Schematic of the expression' });
      await expect(drawing.locator('[data-block]')).toHaveCount(9);
      await expect(drawing.getByRole('button', { name: /^latch\(.*60\): / })).toBeVisible();
    },
  );
});

test('an expression changed as a drawing, and a copy of a watcher (LK13)', async ({ page }) => {
  await freshStart(page);
  await addIndicator(page, 'expression', 'Expression');
  const settings = page.getByRole('button', { name: 'Edit Expression', exact: true });
  await pane(page, 'Expr')
    .getByRole('button', { name: /^Edit settings: Expr/ })
    .click();
  await settings.click();
  const editor = page.getByRole('dialog', { name: 'Expression', exact: true });
  const text = editor.getByRole('textbox', { name: 'Expression text' });
  const drawing = editor.getByRole('group', { name: 'Schematic of the expression' });
  const list = page.getByRole('listbox', { name: 'Blocks that fit' });
  /** Fill the first empty input with the first block found by `words`. */
  const fill = async (words: string) => {
    await drawing
      .getByRole('button', { name: /: empty$/ })
      .first()
      .click();
    await expect(list.getByRole('option').first()).toBeVisible();
    await page.getByRole('combobox', { name: 'Search blocks' }).fill(words);
    await page.keyboard.press('Enter');
    await expect(list).toBeHidden();
  };
  await demoStep(
    page,
    '1871',
    'A rule drawn from nothing: each empty input opens a list of what fits it, and the text follows',
    async () => {
      await text.fill('');
      for (const words of ['both are', 'below', 'rsi', '30']) await fill(words);
      await expect(text).toHaveValue('');
      await fill('held(close > sma(20), 2)');
      await expect(text).toHaveValue('rsi(14) < 30 and held(close > sma(20), 2)');
    },
  );
  await demoStep(
    page,
    '1872',
    'A block taken out leaves an empty input and a loose part; a wire is dragged back; one undo',
    async () => {
      await block(drawing, 'held(close > sma(20), 2)').click();
      await page.keyboard.press('Delete');
      await expect(editor).toContainText('1 loose part');
      const loose = (await block(drawing, 'close > sma(20)').getAttribute('data-block')) ?? '';
      await drawing
        .locator(`[data-out="${loose}"]`)
        .dragTo(drawing.getByRole('button', { name: /: empty$/ }));
      await expect(text).toHaveValue('rsi(14) < 30 and close > sma(20)');
      await page.keyboard.press('Control+z');
      await page.keyboard.press('Control+z');
      await expect(block(drawing, 'held(close > sma(20), 2)')).toBeVisible();
      await page.keyboard.press('Control+y');
      await page.keyboard.press('Control+y');
      await expect(text).toHaveValue('rsi(14) < 30 and close > sma(20)');
      await editor.getByRole('button', { name: 'Use expression' }).click();
      await expect(editor).toBeHidden();
    },
  );
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  await demoStep(
    page,
    '1873',
    'Edit rule in the Schematic tab: another operator, and the chart changes at Use expression',
    async () => {
      await page.getByRole('button', { name: /^Schematic: Expr/ }).click();
      await page.locator('#side-panel').getByRole('button', { name: 'Edit rule' }).click();
      await block(drawing, 'rsi(14) < 30').click();
      await editor.getByRole('combobox', { name: 'Change to' }).selectOption('<=');
      await expect(text).toHaveValue('rsi(14) <= 30 and close > sma(20)');
      await editor.getByRole('button', { name: 'Use expression' }).click();
      await expect(block(page.locator('#side-panel'), 'rsi(14) <= 30')).toBeVisible();
    },
  );
  const made = (await (await page.request.post('/api/alerts', { data: LANES })).json()) as {
    id: string;
  };
  const watchers = async () =>
    (
      (await (await page.request.get('/api/alerts')).json()) as {
        alerts: { id: string; title: string; active: boolean }[];
      }
    ).alerts.filter((a) => a.title.startsWith(LANES.title));
  try {
    await demoStep(
      page,
      '1874',
      'Edit a copy: a watcher’s whole rule in its form, saved as a new one, the original paused',
      async () => {
        await openTab(page, 'Alerts');
        await page.getByRole('tab', { name: 'Watchers' }).click();
        await page.getByRole('button', { name: `Edit a copy: ${LANES.title}` }).click();
        const form = page.getByRole('dialog', { name: 'Edit a copy of a watcher' });
        await expect(form.getByRole('checkbox', { name: /^Pause / })).toBeChecked();
        await form.getByRole('button', { name: 'Create watcher' }).click();
        await expect(form).toBeHidden();
        await expect(
          page.getByRole('button', { name: `Resume ${LANES.title}`, exact: true }),
        ).toBeVisible();
        await expect(
          page.getByRole('button', { name: `Pause ${LANES.title} (copy)`, exact: true }),
        ).toBeVisible();
      },
    );
  } finally {
    for (const a of await watchers()) await page.request.delete(`/api/alerts/${a.id}`);
    await page.request.delete(`/api/alerts/${made.id}`);
  }
});

test('a watcher that is a state machine (LK14)', async ({ page }) => {
  await freshStart(page);
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.type('spy');
  await page
    .getByRole('dialog', { name: 'Symbol search' })
    .getByRole('option', { name: /^SPY/ })
    .first()
    .click();
  await expect(page.getByLabel('Price legend')).toContainText('SPDR S&P 500');
  await openTab(page, 'Alerts');
  await page.getByRole('tab', { name: 'Watchers' }).click();
  await page.getByRole('button', { name: 'Create watcher' }).first().click();
  const form = page.getByRole('dialog', { name: 'Create watcher' });
  const drawing = form.getByRole('group', { name: 'State machine' });
  await demoStep(
    page,
    '1896',
    'A state machine: Idle, then named states, each with what leaves it, its time limit and what it remembers',
    async () => {
      await form.getByRole('combobox', { name: 'Watcher rule kind' }).selectOption('machine');
      await form
        .getByRole('combobox', { name: 'Watcher template' })
        .selectOption({ label: 'Breakout, pullback, continuation (20-bar high)' });
      await lineOf(drawing, '3').click();
      await expect(form.getByRole('textbox', { name: 'State 3 name' })).toHaveValue('Continuation');
      await expect(form.getByRole('checkbox', { name: 'State 3 rings on entering' })).toBeChecked();
      await expect(form.getByRole('combobox', { name: 'Watcher trigger' })).toBeHidden();
    },
  );
  await demoStep(
    page,
    '1897',
    'A condition reads what a state remembered: @top is the high before the pullback',
    async () => {
      await lineOf(drawing, '2 0').click();
      await form.getByRole('button', { name: 'Edit State 2 row 1 condition' }).click();
      const editor = page.getByRole('dialog', { name: 'Expression', exact: true });
      const text = editor.getByRole('textbox', { name: 'Expression text' });
      await text.fill('close > @to');
      await editor
        .getByRole('list', { name: 'Suggestions' })
        .getByRole('button', { name: '@top' })
        .click();
      await expect(text).toHaveValue('close > @top');
      await expect(block(editor, 'close > @top')).toBeVisible();
      await editor.getByRole('button', { name: 'Use expression' }).click();
    },
  );
  try {
    await demoStep(
      page,
      '1898',
      'The Watch board: each symbol’s state, the bars left in it, and the prices it remembers',
      async () => {
        await form.getByRole('button', { name: 'Create watcher' }).click();
        await expect(form).toBeHidden();
        await page.keyboard.press('Alt+Shift+8');
        const row = page
          .getByRole('region', { name: 'Watch board rows' })
          .getByRole('row')
          .filter({ hasText: 'SPY' });
        await row.getByRole('button', { name: /^Pullback \(\d+ bars? left\)$/ }).click();
        const detail = page.getByRole('region', { name: /continuation on SPY$/ });
        await expect(detail).toContainText('→ Continuation: close > @top');
        const kept = detail.getByRole('table', { name: 'Remembered values' });
        await expect(kept.getByRole('row').filter({ hasText: '@level' })).toContainText(
          /\d+\.\d\d/,
        );
        await expect(kept.getByRole('row').filter({ hasText: '@top' })).toContainText(/\d+\.\d\d/);
      },
    );
  } finally {
    const { alerts } = (await (await page.request.get('/api/alerts')).json()) as {
      alerts: { id: string; title: string }[];
    };
    for (const { id, title } of alerts)
      if (title.startsWith('Breakout, pullback')) await page.request.delete(`/api/alerts/${id}`);
  }
});

test('a state machine seen, checked and changed in its drawing (LK15)', async ({ page }) => {
  await freshStart(page);
  const id = await watchMachine(page, 'breakout_pullback', { title: 'Breakout and pullback' });
  const panel = page.locator('#side-panel');
  const drawing = panel.getByRole('group', { name: 'State machine on AAPL' });
  try {
    await demoStep(
      page,
      '1918',
      'The Schematic tab draws a state machine: beside each row, how many times it moved it in 25 years',
      async () => {
        await page.keyboard.press('Alt+Shift+8');
        await page
          .getByRole('button', { name: 'Schematic: Breakout and pullback on AAPL' })
          .click();
        await expect(panel.getByText(/^Counted on AAPL: 6,500 closed bars/)).toBeVisible();
        await lineOf(drawing, '1 0').click();
        await expect(
          panel.getByText(/to Pullback: 148 of the 163 times it left Breakout/),
        ).toBeVisible();
      },
    );
    await demoStep(
      page,
      '1919',
      'Under the crosshair: the state after that bar, how long it is in it, and the row that moved it',
      async () => {
        const box = await page.getByTestId('chart-canvas').boundingBox();
        if (box === null) throw new Error('no chart');
        const step = panel.getByText(/^Entered on this bar from/);
        for (let x = box.width - 90; x > 40 && !(await step.isVisible()); x -= 5)
          await crosshairTo(page, box.x + x, box.y + 100);
        await expect(step).toBeVisible();
        await expect(drawing.locator('[aria-current="true"]')).toContainText('entered now');
      },
    );
    await demoStep(
      page,
      '1920',
      'What followed each state, as the Event study measures it: under 20 cases it says Too few',
      async () => {
        await panel.getByRole('button', { name: 'Measure what followed' }).click();
        const followed = panel.getByRole('table', { name: /^What followed/ });
        await expect(followed.getByRole('row').filter({ hasText: 'Continuation' })).toBeVisible();
      },
    );
    await demoStep(
      page,
      '1921',
      'Its states as a lane under the chart, with a mark on each entry that rings',
      async () => {
        await page.keyboard.press('Alt+Shift+8');
        await page
          .getByRole('button', { name: 'Logic analyzer: Breakout and pullback on AAPL' })
          .click();
        const lane = page.getByRole('region', { name: 'Logic analyzer' }).locator('[data-lane]');
        await expect(lane).toHaveCount(1);
        await expect(lane.locator('[data-state]')).toHaveText(
          /^(Idle|Breakout|Pullback|Continuation)$/,
        );
      },
    );
    await demoStep(
      page,
      '1922',
      'A copy changed in its drawing: an arrow pulled to another state, and the counts follow',
      async () => {
        await panel.getByRole('button', { name: 'Edit a copy' }).click();
        const form = page.getByRole('dialog', { name: 'Edit a copy of a watcher' });
        const edited = form.getByRole('group', { name: 'State machine' });
        await expect(lineOf(edited, '1 0')).toContainText('148');
        await pullArrow(page, edited, '1 0', '3');
        await expect(form.getByRole('combobox', { name: 'State 1 row 1 goes to' })).toHaveValue(
          '3',
        );
        await expect(form.getByText('No counts yet. Pullback: nothing goes to it')).toBeVisible();
        await pullArrow(page, edited, '1 0', '2');
        await expect(lineOf(edited, '1 0')).toContainText('148');
        await form.getByRole('button', { name: 'Cancel', exact: true }).click();
        await expect(form).toBeHidden();
      },
    );
  } finally {
    await page.request.delete(`/api/alerts/${id}`);
  }
});

test('the close of the phase: the page to start from, and two repairs (LK16)', async ({ page }) => {
  await freshStart(page);
  await demoStep(
    page,
    '1955',
    'The page to start from: one rule through every screen of the phase, step by step',
    async () => {
      await openLearnPage(page, 'rules and logic');
      const learn = page.getByRole('complementary', { name: /^Rules and logic/ });
      await expect(learn).toContainText('One rule, four pictures');
      await page.keyboard.press('Escape');
    },
  );
  await demoStep(
    page,
    '1956',
    'In the drawing of an expression, a block’s fields take one value after another',
    async () => {
      await addIndicator(page, 'expression', 'Expression');
      const legend = pane(page, 'Expr');
      await legend.getByRole('button', { name: /^Edit settings: Expr/ }).click();
      await page.getByRole('button', { name: 'Edit Expression', exact: true }).click();
      const editor = page.getByRole('dialog', { name: 'Expression', exact: true });
      const text = editor.getByRole('textbox', { name: 'Expression text' });
      await text.fill('macd(12, 26, 9).macd > 0');
      const drawing = editor.getByRole('group', { name: 'Schematic of the expression' });
      await block(drawing, 'macd(12, 26, 9).macd').click();
      await editor.getByRole('textbox', { name: 'Fast length' }).fill('8');
      await page.keyboard.press('Tab');
      await page.keyboard.type('30', { delay: 120 });
      await editor.getByRole('button', { name: 'Use expression' }).click();
      await expect(page.getByRole('textbox', { name: 'Expression', exact: true })).toHaveValue(
        'macd(8, 30, 9).macd > 0',
      );
      await page.keyboard.press('Escape');
    },
  );
  await demoStep(
    page,
    '1957',
    'A deleted watcher that is put back keeps its lanes’ names, and the open Logic analyzer',
    async () => {
      const made = await page.request.post('/api/alerts', { data: LANES });
      expect(made.ok()).toBe(true);
      await page.keyboard.press('Alt+Shift+8');
      await page.getByRole('button', { name: `Logic analyzer: ${LANES.title} on AAPL` }).click();
      const lanes = page.getByRole('region', { name: 'Logic analyzer' });
      await lanes.getByRole('button', { name: 'Edit lane: any of' }).click();
      await page
        .getByRole('dialog', { name: /^Edit lane: / })
        .getByLabel('Name')
        .fill('Dip');
      await page.keyboard.press('Escape');
      await openTab(page, 'Alerts');
      await page.getByRole('tab', { name: 'Watchers' }).click();
      await page.getByRole('button', { name: `Delete ${LANES.title}` }).click();
      await expect(lanes).toContainText('This watcher is not in your alerts');
      await page.getByRole('button', { name: 'Undo', exact: true }).click();
      await expect(foldOf(lanes, 'Dip')).toBeVisible();
    },
  );
});
