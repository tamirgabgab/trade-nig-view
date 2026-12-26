import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';

import type { JournalDay } from '../api/journal.ts';
import { DayNote } from './DayNote.tsx';
import { setAmountsHidden } from './formatNumber.ts';

// XY4 (code review): a save is on the revision of the text it started from.

const note = (text: string, revision: number): JournalDay => ({
  day: '2026-11-03',
  text,
  revision,
  updated_at: 'x',
});

let sent: { revision: number; text: string }[] = [];

beforeEach(() => {
  sent = [];
  vi.stubGlobal(
    'fetch',
    vi.fn((_url: string, init?: RequestInit) => {
      const body = JSON.parse((init?.body as string | undefined) ?? '{}') as {
        revision: number;
        text: string;
      };
      sent.push(body);
      const answer = {
        day: '2026-11-03',
        text: body.text,
        revision: body.revision + 1,
        updated_at: '',
      };
      return Promise.resolve(
        new Response(JSON.stringify(init?.method === 'PUT' ? answer : { days: [] }), {
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function setUp(first: JournalDay | undefined) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return render(<DayNote day="2026-11-03" note={first} focus={0} />, { wrapper });
}

it('hides the amounts in it until it is written in, and saves what was written (WV9)', async () => {
  const user = userEvent.setup();
  setAmountsHidden(true);
  setUp(note('Sold 100 for ₪28,000', 1));
  const box = screen.getByRole('textbox');
  expect((box as HTMLTextAreaElement).value).not.toMatch(/100|28,000/);
  expect(box).toHaveAttribute('readonly');
  await user.type(box, '!');
  expect(box).toHaveValue('Sold 100 for ₪28,000!');
  await user.click(screen.getByRole('button', { name: 'Save note' }));
  expect(sent[0]).toEqual({ revision: 1, text: 'Sold 100 for ₪28,000!' });
  expect((box as HTMLTextAreaElement).value).not.toMatch(/100|28,000/);
  setAmountsHidden(false);
});

it('an edit started on revision 1 is saved on 1, though a newer one came meanwhile', async () => {
  const user = userEvent.setup();
  const view = setUp(note('Old', 1));
  await user.type(screen.getByRole('textbox'), ' and more');
  view.rerender(<DayNote day="2026-11-03" note={note('Theirs', 2)} focus={0} />);
  expect(screen.getByRole('textbox')).toHaveValue('Old and more');
  await user.click(screen.getByRole('button', { name: 'Save note' }));
  expect(sent[0]).toEqual({ revision: 1, text: 'Old and more' });
});

it('unedited, a note read after the day was opened is shown and saved on its revision', async () => {
  const user = userEvent.setup();
  const view = setUp(undefined);
  view.rerender(<DayNote day="2026-11-03" note={note('Read later', 3)} focus={0} />);
  expect(screen.getByRole('textbox')).toHaveValue('Read later');
  expect(screen.getByRole('button', { name: 'Save note' })).toBeDisabled();
  await user.type(screen.getByRole('textbox'), '!');
  await user.click(screen.getByRole('button', { name: 'Save note' }));
  expect(sent[0]).toEqual({ revision: 3, text: 'Read later!' });
});

it('text not saved is there after another day and back, until it is saved (WV6)', async () => {
  const user = userEvent.setup();
  const first = setUp(note('Old', 1));
  await user.type(screen.getByRole('textbox'), ' and more');
  first.unmount();
  const second = setUp(note('Old', 1));
  expect(screen.getByRole('textbox')).toHaveValue('Old and more');
  await user.click(screen.getByRole('button', { name: 'Save note' }));
  expect(sent[0]).toEqual({ revision: 1, text: 'Old and more' });
  await screen.findByText('Saved');
  second.unmount();
  setUp(note('Old and more', 2));
  expect(screen.getByRole('textbox')).toHaveValue('Old and more');
  expect(screen.getByRole('button', { name: 'Save note' })).toBeDisabled();
});

it.each([' and more', '{Backspace}{Backspace}{Backspace}{Backspace}'])(
  'what is typed (%s) while a save is on its way is not lost to its answer (WV6)',
  async (typed) => {
    const user = userEvent.setup();
    const quick = fetch;
    let answer = () => {};
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
      const got = await quick(url, init);
      if (init?.method === 'PUT') await new Promise<void>((resolve) => (answer = resolve));
      return got;
    });
    const view = setUp(undefined);
    await user.type(screen.getByRole('textbox'), 'Mine');
    await user.click(screen.getByRole('button', { name: 'Save note' }));
    await user.type(screen.getByRole('textbox'), typed);
    // The saved note is read again before the answer is.
    view.rerender(<DayNote day="2026-11-03" note={note('Mine', 1)} focus={0} />);
    answer();
    await screen.findByText('Saved');
    const text = typed === ' and more' ? 'Mine and more' : '';
    expect(screen.getByRole('textbox')).toHaveValue(text);
    await user.click(screen.getByRole('button', { name: 'Save note' }));
    expect(sent.at(-1)).toEqual({ revision: 1, text });
  },
);
