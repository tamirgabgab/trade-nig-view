import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Block, SchematicEdit } from '../api/schematic.ts';
import { blockOf } from '../test/schematicBody.ts';
import { BlockEditor } from './BlockEditor.tsx';

const param = (role: string, text: string) => ({ role, text, read: false, options: [] });
const [fast, slow] = [param('fast', '12'), param('slow', '26')];
const macd = (text: string, pins: Block['pins'], more: Block['pins']): Block => ({
  ...blockOf([text], 'macd', text),
  pins,
  edit: { ops: ['macd'], more, grows: false, spare: [] },
});

/** The block's fields, and the changes asked for (`made`: whether they are). */
function show(block: Block, made = true) {
  const asked: SchematicEdit[] = [];
  const fields = (b: Block, settled: boolean) => (
    <BlockEditor
      id={0}
      blocks={[b]}
      settled={settled}
      onPin={() => undefined}
      onEdit={(edit) => {
        asked.push(edit);
        return Promise.resolve(made);
      }}
    />
  );
  const { rerender } = render(fields(block, false));
  return {
    asked,
    then: (next: Block, settled = true) => {
      rerender(fields(next, settled));
    },
  };
}

const field = (name: string) => screen.getByRole('textbox', { name });

it('keeps what is typed with its parameter when a value moves it (LK16)', async () => {
  const user = userEvent.setup();
  const { asked, then } = show(macd('macd()', [], [fast, slow, param('signal', '9')]));
  await user.clear(field('signal'));
  await user.type(field('signal'), '5{Enter}');
  await user.clear(field('fast'));
  await user.type(field('fast'), '8');
  then(macd('macd(signal=5)', [param('signal', '5')], [fast, slow]));
  expect(field('signal')).toHaveValue('5');
  expect(field('fast')).toHaveValue('8');
  expect(field('fast')).toHaveFocus();
  await user.tab();
  expect(asked.at(-1)).toEqual({ do: 'give', block: 0, pin: 1, role: 'fast', text: '8' });
  expect(asked).toHaveLength(2);
});

it('has the block’s value again after a refused one is cleared (LK16)', async () => {
  const user = userEvent.setup();
  const { asked, then } = show(macd('macd(12)', [fast], []), false);
  await user.clear(field('fast'));
  await user.type(field('fast'), 'abc{Enter}');
  then(macd('macd(12)', [fast], []));
  expect(field('fast')).toHaveValue('abc'); // to be corrected
  await user.clear(field('fast'));
  await user.tab();
  expect(field('fast')).toHaveValue('12');
  expect(asked).toHaveLength(1);
  // Corrected by hand to what the block has: nothing to ask.
  await user.clear(field('fast'));
  await user.type(field('fast'), '12');
  await user.tab();
  expect(asked).toHaveLength(1);
});
