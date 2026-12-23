import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useEffect } from 'react';

import type { SchematicBody } from '../api/schematic.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { blockOf, schematicOf } from '../test/schematicBody.ts';
import { ExpressionSchematic } from './ExpressionSchematic.tsx';
import { type ExpressionDraft, useExpressionDraft } from './useExpressionDraft.ts';

let draft: ExpressionDraft;
let answers: (() => void)[] = [];

function Host() {
  const mine = useExpressionDraft('sma(20)');
  useEffect(() => {
    draft = mine;
  });
  return (
    <ExpressionSchematic
      draft={mine}
      wrong={false}
      interval="1D"
      reads={null}
      want="any"
      span={[0, 0]}
      onPick={() => undefined}
    />
  );
}

const fields = (text: string) => screen.queryByRole('group', { name: `Block ${text}` });
/** The next drawing is in. */
const answer = async () => {
  await waitFor(() => {
    expect(answers).toHaveLength(1);
  });
  act(() => {
    answers.pop()?.();
  });
};

it('keeps a block’s fields while its own value is drawn, and no other change’s (LK16)', async () => {
  answers = [];
  stubApi({
    '/api/schematic': async (_url, init) => {
      const body = JSON.parse(init?.body as string) as SchematicBody;
      await new Promise<void>((done) => answers.push(done));
      const text = body.of.kind === 'expression' ? body.of.text : '';
      const block = {
        ...blockOf([text], 'sma', text),
        pins: [{ text: /\d+/.exec(text)?.[0] ?? '', read: false, options: [] }],
        edit: { ops: ['sma'], more: [], grows: false },
      };
      return jsonResponse({ ...schematicOf(body), lines: [text], blocks: [block], root: 0 });
    },
    '/api/schematic/edit': (_url, init) => {
      const { edit } = JSON.parse(init?.body as string) as { edit: { text: string } };
      return jsonResponse({ text: `sma(${edit.text})`, draft: [], whole: true, block: 0 });
    },
  });
  const user = userEvent.setup();
  renderWithQuery(<Host />);
  act(() => {
    draft.accept('sma(20)');
  });
  await answer();
  const value = await screen.findByRole('textbox');
  await user.clear(value);
  await user.type(value, '10{Enter}');
  await waitFor(() => {
    expect(draft.text).toBe('sma(10)');
  });
  expect(fields('sma(20)')).toBeInTheDocument(); // its drawing is not in yet
  await answer();
  await waitFor(() => {
    expect(fields('sma(10)')).toBeInTheDocument();
  });

  act(() => {
    draft.type('ema(9)');
    draft.accept('ema(9)');
  });
  expect(fields('sma(10)')).toBeNull(); // another text: its blocks are not the shown ones
  await answer();
  await waitFor(() => {
    expect(fields('ema(9)')).toBeInTheDocument();
  });
  act(() => draft.undo?.()); // back to a text that a value once made
  expect(fields('ema(9)')).toBeNull();
});
