import { fireEvent, render, screen } from '@testing-library/react';

import { JournalSettingsFields } from './JournalSettingsFields.tsx';
import { JOURNAL_DEFAULTS } from './journalView.ts';

it('edits the decisions a tag needs in the lessons (LP4)', () => {
  const edit = vi.fn();
  render(<JournalSettingsFields journal={JOURNAL_DEFAULTS} edit={edit} />);
  const field = screen.getByRole('spinbutton', { name: 'Decisions a tag needs' });
  expect(field).toHaveValue(5);
  fireEvent.change(field, { target: { value: '12' } });
  fireEvent.keyDown(field, { key: 'Enter' });
  expect(edit).toHaveBeenCalledWith({ min_tag: 12 });
  fireEvent.change(field, { target: { value: '0' } });
  fireEvent.blur(field);
  expect(edit).toHaveBeenCalledTimes(1); // 0 is under its least, 1
});
