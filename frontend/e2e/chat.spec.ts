import { expect, test, type Page } from '@playwright/test';

import { claudeOn, clearDrawings, freshStart } from './fixtures.ts';

/**
 * XY8 and XY9 (ADR 0180): the chat panel opens beside the chart (rail button and Ctrl+/), asks a
 * question, shows the recorded answer as it streams with its tool row and its cost, and its link
 * opens the guide at the section. The e2e backend has no key: the answer is stubbed, in the
 * backend's own event format.
 */

const sse = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
const USAGE = {
  model: 'claude-opus-5-5',
  calls: 2,
  input_tokens: 1234,
  output_tokens: 567,
  cache_read_tokens: 8900,
  cache_write_tokens: 0,
  cost_usd: 0.0412,
  task: 'chat',
  effort: 'medium',
  max_tokens: 16000,
};
const TEXT = 'The watchlist is on the right. See [The watchlist](learn:guide-chart#the-watchlist).';
const TOOL = { id: 't1', name: 'learn_page', input: { slug: 'guide-chart' } };

test.beforeEach(async ({ page }) => {
  await clearDrawings(page); // a proposal's line may be left from a failed run
  await freshStart(page);
  await expect(page.getByLabel('Price legend').locator('[data-field="C"]')).toBeVisible();
});

test('without a key the panel says Claude is off', async ({ page }) => {
  await page.keyboard.press('Control+Slash');
  const panel = page.getByRole('region', { name: 'Claude chat' });
  await expect(panel.getByText(/Claude is off/)).toBeVisible();
  await expect(panel.getByRole('textbox', { name: 'Ask Claude' })).toBeDisabled();
  await page.keyboard.press('Control+Slash');
  await expect(panel).toBeHidden();
});

test('a question streams its answer, its tool row, its cost and a link to the guide', async ({
  page,
}) => {
  await claudeOn(page);
  let sent: Record<string, unknown> | null = null;
  await page.route('**/api/assistant/chat', async (route) => {
    sent = route.request().postDataJSON() as Record<string, unknown>;
    await route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream' },
      body: [
        sse('start', { conversation_id: 1, title: 'Where is the watchlist?' }),
        sse('tool_call', TOOL),
        sse('tool_result', { id: 't1', ok: true, result: '{"answer":{"slug":"guide-chart"}}' }),
        sse('text', { text: TEXT }),
        sse('cost', { usage: USAGE }),
        sse('done', {
          message: {
            role: 'assistant',
            at: 1,
            screen: false,
            parts: [
              { kind: 'tool', ...TOOL, ok: true, result: '{"answer":{"slug":"guide-chart"}}' },
              { kind: 'text', text: TEXT },
            ],
            usage: USAGE,
            stopped: false,
            error: null,
          },
        }),
      ].join(''),
    });
  });
  await page.reload();
  await page.getByRole('button', { name: 'Show claude chat' }).click();
  const panel = page.getByRole('region', { name: 'Claude chat' });
  const box = panel.getByRole('textbox', { name: 'Ask Claude' });
  await expect(box).toBeEnabled();
  await box.fill('Where is the watchlist?');
  await box.press('Enter');
  await expect(panel.getByText('read: guide-chart guide page')).toBeVisible();
  await expect(panel.getByText('The watchlist is on the right.')).toBeVisible();
  await expect(panel.getByText(/about \$0\.04 · 2 rounds/)).toBeVisible();
  expect(sent).toMatchObject({
    text: 'Where is the watchlist?',
    screen: { view: 'chart', symbol: expect.any(String) as unknown, interval: '1D' },
  });
  await panel.getByRole('link', { name: 'The watchlist' }).click();
  const drawer = page.getByRole('complementary', { name: 'The chart' });
  await expect(drawer.getByRole('heading', { name: 'The watchlist' })).toBeVisible();
});

test('on another view the chat opens over the page, takes a question and sends its tab', async ({
  page,
}) => {
  await claudeOn(page);
  let sent: Record<string, unknown> | null = null;
  await page.route('**/api/assistant/chat', async (route) => {
    sent = route.request().postDataJSON() as Record<string, unknown>;
    await route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream' },
      body:
        sse('start', { conversation_id: 2, title: 'Hi' }) +
        sse('text', { text: 'Hello. See [Compare](learn:guide-planner#compare).' }),
    });
  });
  await page.reload();
  await page.getByRole('button', { name: 'Planner' }).click();
  await page.keyboard.press('Control+Slash');
  const drawer = page.getByRole('complementary', { name: 'Claude chat' });
  const box = drawer.getByRole('textbox', { name: 'Ask Claude' });
  await expect(box).toBeEnabled();
  await box.fill('Hi');
  await box.press('Enter');
  await expect(drawer.getByText(/Hello\./)).toBeVisible();
  expect(sent).toMatchObject({ screen: { view: 'planner' } });
  // Its guide link opens the learn page over the chat (a click fails on a covered button).
  await drawer.getByRole('link', { name: 'Compare' }).click();
  const learn = page.getByRole('complementary', { name: 'Planner', exact: true });
  await expect(learn.getByRole('heading', { name: 'Compare' })).toBeVisible();
  await learn.getByRole('button', { name: 'Close learn panel' }).click();
  await expect(learn).toBeHidden();
  await expect(drawer).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  await page.getByRole('button', { name: 'Claude chat', exact: true }).click();
  await expect(drawer).toBeVisible();
});

/** XY10 (ADR 0182): a recorded answer that proposes, in the backend's event format. */
const proposal = (kind: string, body: unknown, symbol: string | null = null) => ({
  id: `toolu_${kind}`,
  kind,
  state: 'proposed',
  reason: 'A level the price turned at.',
  symbol,
  basis: [{ label: 'Last', value: 187.5, tool: 'quotes' }],
  body,
  error: null,
});
const LINE = {
  id: 'claude-e2e',
  type: 'horizontal_line',
  points: [{ time: 1_795_000_000, price: 187.5 }],
  style: { line_color: '#2962FF', line_width: 2, line_style: 'dashed' },
  props: {},
  locked: false,
  hidden: false,
  z: 0,
  created_at: '',
  updated_at: '',
  author: 'claude',
};

async function proposing(page: Page, card: ReturnType<typeof proposal>): Promise<void> {
  await claudeOn(page);
  await page.route('**/api/assistant/chat', (route) =>
    route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream' },
      body:
        sse('start', { conversation_id: 3, title: 'Propose' }) +
        sse('proposal', card) +
        sse('done', {
          message: {
            role: 'assistant',
            at: 1,
            screen: false,
            parts: [{ kind: 'proposal', proposal: card }],
            usage: USAGE,
            stopped: false,
            error: null,
          },
        }),
    }),
  );
  // The card's state is kept with the conversation (not in the e2e backend's store here).
  await page.route('**/api/assistant/conversations/3/proposals/*', (route) =>
    route.fulfill({ json: card }),
  );
  await page.reload();
}

async function claudeLines(page: Page): Promise<number> {
  const response = await page.request.get('/api/drawings/AAPL');
  const { drawings } = (await response.json()) as { drawings: { author?: string }[] };
  return drawings.filter((d) => d.author === 'claude').length;
}

test('a proposed line is applied on the chart as Claude’s and undone', async ({ page }) => {
  await proposing(page, proposal('drawing', { symbol: 'AAPL', drawing: LINE }, 'AAPL'));
  await page.getByRole('button', { name: 'Show claude chat' }).click();
  const panel = page.getByRole('region', { name: 'Claude chat' });
  const box = panel.getByRole('textbox', { name: 'Ask Claude' });
  await box.fill('Where is the support?');
  await box.press('Enter');
  const card = panel.getByRole('region', { name: /Claude's proposal/ });
  await expect(card.getByText('Draw a horizontal line at 187.50 on AAPL')).toBeVisible();
  await expect(card.getByText(/Last: 187\.50 · from quotes/)).toBeVisible();
  await card.getByRole('button', { name: 'Apply' }).click();
  await expect(card.getByText('Applied.')).toBeVisible();
  await expect.poll(() => claudeLines(page)).toBe(1);
  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(card.getByRole('button', { name: 'Apply' })).toBeVisible();
  await expect.poll(() => claudeLines(page)).toBe(0);
});

test('from the drawer on another view: an indicator applied, then undone on the chart', async ({
  page,
}) => {
  await proposing(page, proposal('indicator', { id: 'rsi', params: { length: 21 } }));
  await page.getByRole('button', { name: 'Planner' }).click();
  await page.keyboard.press('Control+Slash');
  const drawer = page.getByRole('complementary', { name: 'Claude chat' });
  const box = drawer.getByRole('textbox', { name: 'Ask Claude' });
  await box.fill('Add an RSI');
  await box.press('Enter');
  const card = drawer.getByRole('region', { name: /Claude's proposal/ });
  await expect(
    card.getByText('Add Relative Strength Index (length 21) to the chart'),
  ).toBeVisible();
  await card.getByRole('button', { name: 'Apply' }).click();
  await expect(card.getByText('Applied.')).toBeVisible();
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'Chart', exact: true }).click();
  const pane = page.getByRole('list', { name: 'RSI 21 pane' });
  await expect(pane).toBeVisible();
  await page.getByTestId('chart-canvas').click();
  await page.keyboard.press('Control+z');
  await expect(pane).toBeHidden();
});
