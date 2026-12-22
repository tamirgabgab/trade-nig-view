import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import type { IndicatorInfo } from '../api/indicators.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ExpressionParam } from './ExpressionParam.tsx';
import { TryIt } from './lab/TryIt.tsx';
import { MyIndicatorEntry } from './MyIndicatorEntry.tsx';

const EXPR: IndicatorInfo = {
  id: 'expr',
  version: 1,
  name: 'Expression',
  shortName: 'Expr',
  category: 'oscillators',
  categoryLabel: 'Oscillators',
  overlay: false,
  params: [
    {
      name: 'expression',
      type: 'text',
      default: 'close',
      label: 'Expression',
      min: null,
      max: null,
      step: null,
      options: [],
      optionLabels: [],
      requires: null,
    },
  ],
  outputs: [],
  levels: [],
  levelFill: null,
  learnSlug: 'expression',
  description: '',
  intradayOnly: false,
  higherInterval: false,
};

beforeEach(() => {
  stubApi({
    '/api/expressions': { body: { expressions: [], functions: [], names: [] } },
    '/api/expressions/check': (_url, init) => {
      const { text } = JSON.parse(init?.body as string) as { text: string };
      return jsonResponse(
        text.endsWith('>')
          ? { ok: false, column: text.length + 1, message: 'expected a value' }
          : { ok: true, text, kind: 'number', lookback: 1, price: true },
      );
    },
    '/api/lab': { status: 503, body: { title: 'off' } },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('ExpressionParam (NT3)', () => {
  it('does not set a text the check refuses, even without a saved name', async () => {
    const user = userEvent.setup();
    const commit = vi.fn();
    renderWithQuery(
      <ExpressionParam label="Expression" value="close" interval="1D" onCommit={commit} />,
    );
    const field = screen.getByRole('textbox', { name: 'Expression' });
    await user.clear(field);
    await user.type(field, 'sma(20) >');
    await user.tab();
    expect(await screen.findByRole('alert')).toHaveTextContent('expected a value');
    expect(commit).not.toHaveBeenCalled();
  });

  it('sets an emptied field only where the text is optional (LK10)', async () => {
    const user = userEvent.setup();
    const commit = vi.fn();
    const field = (optional: boolean) => (
      <ExpressionParam
        label="Expression"
        value="close"
        interval="1D"
        onCommit={commit}
        optional={optional}
      />
    );
    const needed = renderWithQuery(field(false));
    await user.clear(screen.getByRole('textbox', { name: 'Expression' }));
    await user.tab();
    expect(commit).not.toHaveBeenCalled();
    needed.unmount();
    renderWithQuery(field(true));
    await user.clear(screen.getByRole('textbox', { name: 'Expression' }));
    await user.tab();
    expect(commit).toHaveBeenCalledExactlyOnceWith('');
  });

  it('shows the new value when the parameter changes elsewhere', async () => {
    const user = userEvent.setup();
    function Host() {
      const [value, setValue] = useState('close > sma(50)');
      return (
        <>
          <ExpressionParam label="Expression" value={value} interval="1D" onCommit={setValue} />
          <button
            type="button"
            onClick={() => {
              setValue('close');
            }}
          >
            Reset
          </button>
        </>
      );
    }
    renderWithQuery(<Host />);
    await user.click(screen.getByRole('button', { name: 'Reset' }));
    expect(screen.getByRole('textbox', { name: 'Expression' })).toHaveValue('close');
  });

  it('is a text field in Try it and in my defaults, not a slider or an empty menu', async () => {
    const user = userEvent.setup();
    const tryIt = renderWithQuery(<TryIt spec={EXPR} initial={{}} />);
    expect(screen.queryByRole('slider')).not.toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Expression' })).toHaveValue('close');
    tryIt.unmount();
    renderWithQuery(
      <MyIndicatorEntry spec={EXPR} mine={{ params: { expression: 'high' }, styles: {} }} />,
    );
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
    const field = screen.getByRole('textbox', { name: 'Expression Expression' });
    await user.clear(field);
    await user.type(field, 'low');
    await user.tab();
    await waitFor(() => {
      expect(useMyDefaults.getState().indicators.expr?.params.expression).toBe('low');
    });
  });
});
