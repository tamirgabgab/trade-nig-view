import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import { INDICATORS, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ExpressionField } from './ExpressionField.tsx';
import { ModalShell } from './ModalShell.tsx';

let saved: unknown[] = [];

beforeEach(() => {
  saved = [];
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
    '/api/expressions/up': (_url, init) => {
      saved.push(JSON.parse(init?.body as string));
      return jsonResponse({ name: 'up', text: 'rsi(14)', revision: 1, updated_at: '' });
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function Host({ onClose = () => undefined }: { onClose?: () => void }) {
  const [text, setText] = useState('');
  return (
    <ModalShell title="Outer" onClose={onClose}>
      <ExpressionField value={text} onChange={setText} interval="1D" label="Row" />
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
});
