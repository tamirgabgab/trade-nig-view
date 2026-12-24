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
/** What a change of the drawing waits for. */
let held: Promise<void> = Promise.resolve();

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

/** The backend: `sma(20)` is one block with one parameter, and a drawing waits for `answer`. */
function setUp() {
  answers = [];
  held = Promise.resolve();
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
    '/api/schematic/edit': async (_url, init) => {
      await held;
      const { edit } = JSON.parse(init?.body as string) as { edit: { text: string } };
      return jsonResponse({ text: `sma(${edit.text})`, draft: [], whole: true, block: 0 });
    },
  });
  renderWithQuery(<Host />);
  act(() => {
    draft.accept('sma(20)');
  });
  return userEvent.setup();
}

it('keeps a block’s fields while its own value is drawn, and no other change’s (LK16)', async () => {
  const user = setUp();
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

it('keeps what is typed in a field while the drawing of the value before it is read (LK16)', async () => {
  const user = setUp();
  await answer();
  const value = await screen.findByRole('textbox');
  await user.clear(value);
  await user.type(value, '10{Enter}');
  await waitFor(() => {
    expect(draft.text).toBe('sma(10)');
  });
  await user.clear(value);
  await user.type(value, '8');
  await answer();
  await waitFor(() => {
    expect(fields('sma(10)')).toBeInTheDocument();
  });
  expect(value).toHaveValue('8');
  await user.tab();
  await waitFor(() => {
    expect(draft.text).toBe('sma(8)');
  });
  // The value that the drawing still shows is a change too: it is not the one that was set last.
  await user.clear(value);
  await user.type(value, '10{Enter}');
  await waitFor(() => {
    expect(draft.text).toBe('sma(10)');
  });
});

it('keeps the fields where the drawing of one value comes while the next is on its way (LK16)', async () => {
  const user = setUp();
  await answer();
  const value = await screen.findByRole('textbox');
  await user.clear(value);
  await user.type(value, '10{Enter}');
  await waitFor(() => {
    expect(draft.text).toBe('sma(10)');
  });
  let go: () => void = () => undefined;
  held = new Promise((done) => {
    go = done;
  });
  await user.clear(value);
  await user.type(value, '8{Enter}');
  await answer();
  await waitFor(() => {
    expect(fields('sma(10)')).toBeInTheDocument();
  });
  expect(value).toHaveValue('8');
  go();
  await waitFor(() => {
    expect(draft.text).toBe('sma(8)');
  });
  expect(fields('sma(10)')).toBeInTheDocument(); // the drawing of 8 is not in yet
  expect(value).toBeInTheDocument(); // the same field: what is under the pointer did not move
  // The first of the two again, while the second is not drawn.
  await user.clear(value);
  await user.type(value, '10{Enter}');
  await waitFor(() => {
    expect(draft.text).toBe('sma(10)');
  });
});
