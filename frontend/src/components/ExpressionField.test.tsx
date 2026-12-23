import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import type { SchematicBody } from '../api/schematic.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { INDICATORS, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { blockOf, schematicOf, TEXT } from '../test/schematicBody.ts';
import { ExpressionField } from './ExpressionField.tsx';
import { ModalShell } from './ModalShell.tsx';
import type { ExpressionReads } from './ruleTarget.ts';

let saved: unknown[] = [];
let drawn: SchematicBody[] = [];
/** A text that reads the saved `$trend` beside a part written as one of its own. */
const SAVED = '$trend and sma(20) > 5';

beforeEach(() => {
  saved = [];
  drawn = [];
  stubApi({
    '/api/indicators': { body: INDICATORS },
    '/api/expressions': {
      body: {
        expressions: [{ name: 'trend', text: 'sma(20) > sma(50)', revision: 1, updated_at: '' }],
        functions: ['rising', 'falling', 'mean'],
        names: ['close', 'hour'],
      },
    },
    '/api/expressions/check': (_url, init) => {
      const { text } = JSON.parse(init?.body as string) as { text: string };
      return jsonResponse(
        text.includes('hour')
          ? { ok: false, column: 9, message: 'hour reads intraday bars only' }
          : { ok: true, text, kind: 'number', lookback: 14, price: false },
      );
    },
    '/api/schematic': (_url, init) => {
      const body = JSON.parse(init?.body as string) as SchematicBody;
      drawn.push(body);
      if (body.of.kind === 'expression' && body.of.interval === '1m' && body.symbol != null)
        return jsonResponse({ status: 502, title: 'Error', detail: 'No 1m bars of AAPL' }, 502);
      const time = body.to == null ? [] : ['2026-12-17', '2026-12-18'];
      const lines = [SAVED];
      if (body.of.kind !== 'expression' || body.of.text !== SAVED)
        return jsonResponse(schematicOf(body, time));
      const { places } = blockOf(lines, '$trend', '$trend');
      return jsonResponse({
        ...schematicOf(body, time),
        // The saved one's parts stand where its name does.
        blocks: [
          { ...blockOf([], 'close', 'close'), places },
          { ...blockOf([], '>', 'close > 1', [0, '1']), places },
          { ...blockOf([], '$trend', '$trend', [1]), places },
          blockOf(lines, 'sma', 'sma(20)'),
          blockOf(lines, '>', 'sma(20) > 5', [3, '5']),
          blockOf(lines, 'and', SAVED, [2, 4]),
        ],
        root: 5,
      });
    },
    '/api/expressions/up': (_url, init) => {
      saved.push(JSON.parse(init?.body as string));
      return jsonResponse({ name: 'up', text: 'rsi(14)', revision: 1, updated_at: '' });
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function Host({
  onClose = () => undefined,
  reads = {},
}: {
  onClose?: () => void;
  reads?: ExpressionReads | null;
}) {
  const [text, setText] = useState('');
  return (
    <ModalShell title="Outer" onClose={onClose}>
      <ExpressionField value={text} onChange={setText} interval="1D" label="Row" reads={reads} />
      <output aria-label="value">{text}</output>
    </ModalShell>
  );
}

describe('ExpressionField (NT3)', () => {
  it('says where the backend found the mistake', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Host />);
    await user.type(screen.getByRole('textbox', { name: 'Row' }), 'close > hour');
    expect(await screen.findByText('Column 9: hour reads intraday bars only')).toBeInTheDocument();
  });

  it('completes names in the full editor, saves one, and Esc closes the editor only', async () => {
    const user = userEvent.setup();
    const outer = vi.fn();
    renderWithQuery(<Host onClose={outer} />);
    await user.click(screen.getByRole('button', { name: 'Edit Row' }));
    const text = await screen.findByRole('textbox', { name: 'Expression text' });
    await user.type(text, 'ris');
    expect(await screen.findByRole('button', { name: 'rising(' })).toBeInTheDocument();
    await user.keyboard('{Tab}');
    expect(text).toHaveValue('rising(');
    await user.type(text, 'sm');
    expect(screen.getByRole('button', { name: 'sma(' })).toBeInTheDocument(); // an indicator
    expect(screen.getByRole('button', { name: 'smma(' })).toBeInTheDocument();
    await user.clear(text);
    await user.type(text, 'rsi(14)');
    await user.type(screen.getByRole('textbox', { name: 'Expression name' }), 'up');
    await user.click(screen.getByRole('button', { name: 'Save expression' }));
    await waitFor(() => {
      expect(saved).toEqual([{ text: 'rsi(14)', revision: 0 }]);
    });
    await user.click(screen.getByRole('button', { name: 'Insert $trend' }));
    expect(text).toHaveValue('rsi(14)$trend');
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('textbox', { name: 'Expression text' })).toBeNull();
    expect(outer).not.toHaveBeenCalled();
  });

  it('keeps typing after a completion in order, before the next frame is drawn', async () => {
    const frames: FrameRequestCallback[] = [];
    vi.stubGlobal('requestAnimationFrame', (f: FrameRequestCallback) => frames.push(f));
    const user = userEvent.setup();
    renderWithQuery(<Host />);
    await user.click(screen.getByRole('button', { name: 'Edit Row' }));
    const text = await screen.findByRole('textbox', { name: 'Expression text' });
    await user.type(text, 'ris');
    await screen.findByRole('button', { name: 'rising(' });
    await user.keyboard('{Tab}s'); // typed before a frame: a late frame must not move the caret
    for (const f of frames.splice(0)) f(0);
    await user.keyboard('m');
    expect(text).toHaveValue('rising(sm');
  });

  it('puts the editor’s text into the field', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Host />);
    await user.click(screen.getByRole('button', { name: 'Edit Row' }));
    await user.type(
      await screen.findByRole('textbox', { name: 'Expression text' }),
      'mean(close, 5)',
    );
    await user.click(screen.getByRole('button', { name: 'Use expression' }));
    expect(screen.getByRole('textbox', { name: 'Row' })).toHaveValue('mean(close, 5)');
  });

  /** The full editor on AAPL's hourly chart, whose last bar is at 3600 s. */
  async function editorWith(text: string, reads: ExpressionReads | null = {}) {
    useChartDataStore.setState({
      data: {
        bars: [{ time: 3600 }] as never,
        decimals: 2,
        hasVolume: false,
        views: [],
        gaps: [],
        series: {
          symbol: 'AAPL',
          interval: '1h',
          adjusted: false,
          transform: 'heikin_ashi',
          extended: true,
        },
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<Host reads={reads} />);
    await user.click(screen.getByRole('button', { name: 'Edit Row' }));
    const area = await screen.findByRole<HTMLTextAreaElement>('textbox', {
      name: 'Expression text',
    });
    await user.type(area, text);
    const drawing = await screen.findByRole(
      'group',
      { name: 'Schematic of the expression' },
      { timeout: 10_000 }, // a refused one is asked for again after a second
    );
    await waitFor(() => {
      expect(drawn.at(-1)?.of).toMatchObject({ text });
    });
    const block = (name: RegExp) => within(drawing).findByRole('button', { name });
    return { user, area, block };
  }

  it('draws the text (LK12): the part at the caret is marked, a click marks the text', async () => {
    const { user, area, block } = await editorWith(TEXT);
    // Up to the chart's last bar (a replay's), on the bars the chart shows.
    expect(drawn.at(-1)).toMatchObject({
      symbol: 'AAPL',
      to: { time: 3600, interval: '1h' },
      of: { interval: '1D', adjusted: false, transform: 'heikin_ashi', extended: false },
    });
    expect(screen.getByText(/values on AAPL’s last 1D bar/)).toBeInTheDocument();
    await user.click(await block(/^rsi\(14\) > 60: /));
    expect(area.value.slice(area.selectionStart, area.selectionEnd)).toBe('rsi(14) > 60');
    act(() => {
      area.focus();
      area.setSelectionRange(TEXT.length - 1, TEXT.length - 1);
    });
    fireEvent.select(area);
    expect(await block(/^sma\(20\): /)).toHaveAttribute('aria-pressed', 'true');
  });

  it('reads the drawing on the bars of what is edited, or on none', async () => {
    await editorWith(TEXT, { adjusted: true, transform: 'none', zone: 'UTC', extended: true });
    expect(drawn.at(-1)?.of).toMatchObject({
      adjusted: true,
      transform: 'none',
      zone: 'UTC',
      extended: true,
    });
  });

  it('draws a default for every chart with no values', async () => {
    await editorWith(TEXT, null);
    expect(drawn.at(-1)).toMatchObject({ symbol: null });
    expect(drawn.at(-1)).not.toHaveProperty('to');
    expect(screen.getByText('The gates of the expression.')).toBeInTheDocument();
  });

  it('draws the gates with no values when the symbol has no such bars, and says why', async () => {
    const { user, area, block } = await editorWith(TEXT, { interval: '1m' });
    expect(await screen.findByText(/^The gates of the expression\. No values: /)).toHaveTextContent(
      'No 1m bars of AAPL',
    );
    expect(await block(/^rsi\(14\) > 60$/)).toBeInTheDocument();
    // The drawing stays as the text goes on (`block` looks in the same one).
    await user.type(area, ' and true');
    await waitFor(() => {
      expect(drawn.at(-1)?.of).toMatchObject({ text: `${TEXT} and true` });
    });
    expect(await block(/^rsi\(14\) > 60$/)).toBeInTheDocument();
  }, 15_000);

  it('marks a part of an opened $name, whose text is only the name; a save draws again', async () => {
    const { user, area, block } = await editorWith(SAVED);
    await user.click(await block(/^Open the 2 parts of \$trend/));
    await user.click(await block(/^close > 1/));
    expect(await block(/^close > 1/)).toHaveAttribute('aria-pressed', 'true');
    expect(area.value.slice(area.selectionStart, area.selectionEnd)).toBe('$trend');
    const before = drawn.length;
    await user.type(screen.getByRole('textbox', { name: 'Expression name' }), 'up');
    await user.click(screen.getByRole('button', { name: 'Save expression' }));
    await waitFor(() => {
      expect(drawn.length).toBeGreaterThan(before);
    });
  });
});
