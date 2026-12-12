import { fireEvent, screen, within } from '@testing-library/react';

import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { JournalTagsFields } from './JournalTagsFields.tsx';

const TAGS = [
  { id: 1, group: 'setup', name: 'Breakout', uses: 2 },
  { id: 9, group: 'emotion', name: 'FOMO', uses: 0 },
];

let calls: { url: string; method: string; body: unknown }[] = [];

beforeEach(() => {
  calls = [];
  useUiStore.setState({ toast: null });
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      const body: unknown = init?.body === undefined ? null : JSON.parse(init.body as string);
      calls.push({ url, method, body });
      const answer =
        method === 'GET'
          ? TAGS
          : method === 'DELETE'
            ? { tag: TAGS[0], decisions: ['aaaaaaaaaaaa', 'bbbbbbbbbbbb'] }
            : { id: 20, group: 'setup', name: 'x', uses: 0 };
      return Promise.resolve(new Response(JSON.stringify(answer)));
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const sent = (method: string) => calls.filter((c) => c.method === method);

it('lists each group’s tags with the decisions holding them', async () => {
  renderWithQuery(<JournalTagsFields />);
  const setup = await screen.findByRole('group', { name: 'Setup tags' });
  expect(await within(setup).findByLabelText('Rename Breakout')).toHaveValue('Breakout');
  expect(setup).toHaveTextContent('2');
  expect(
    within(screen.getByRole('group', { name: 'Mistake tags' })).queryByRole('textbox', {
      name: /^Rename/,
    }),
  ).toBeNull();
});

it('renames on leaving the field, and adds a tag to its group', async () => {
  renderWithQuery(<JournalTagsFields />);
  const name = await screen.findByLabelText('Rename Breakout');
  fireEvent.change(name, { target: { value: 'Range breakout' } });
  fireEvent.blur(name);
  await vi.waitFor(() => {
    expect(sent('PATCH')).toEqual([
      { url: '/api/journal/tags/1', method: 'PATCH', body: { name: 'Range breakout' } },
    ]);
  });
  fireEvent.change(screen.getByLabelText('New mistake tag'), { target: { value: ' Chased ' } });
  fireEvent.click(
    within(screen.getByRole('group', { name: 'Mistake tags' })).getByRole('button', {
      name: 'Add',
    }),
  );
  await vi.waitFor(() => {
    expect(sent('POST')[0]?.body).toEqual({ group: 'mistake', name: 'Chased' });
  });
});

it('deletes a tag and Undo puts it back with its decisions', async () => {
  renderWithQuery(<JournalTagsFields />);
  fireEvent.click(await screen.findByRole('button', { name: 'Delete Breakout' }));
  await vi.waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('Deleted tag: Breakout');
  });
  expect(sent('DELETE')[0]?.url).toBe('/api/journal/tags/1');
  useUiStore.getState().toast?.action?.run();
  await vi.waitFor(() => {
    expect(sent('POST')[0]?.body).toEqual({
      group: 'setup',
      name: 'Breakout',
      decisions: ['aaaaaaaaaaaa', 'bbbbbbbbbbbb'],
    });
  });
});
