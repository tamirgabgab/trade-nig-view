import { expect, test } from '@playwright/test';

import { freshStart } from './fixtures.ts';
import { stubLessons } from './lessonsStub.ts';

// LP4: the Journal tab's Lessons, on a fixed journal answer (lessonsStub.ts).

test('LP4: the lessons by tag, weekday and hour and day, each filtering the decisions', async ({
  page,
}) => {
  await stubLessons(page);
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show trade plan' })
    .click();
  await page.getByRole('tab', { name: 'Journal' }).click();
  const journal = page.getByRole('tabpanel', { name: 'Journal' });
  const lessons = journal.getByRole('region', { name: 'Lessons' });
  await expect(lessons).toContainText('2 entered decisions closed with an R');
  const setup = lessons.getByRole('table', { name: 'Setup tags' });
  await expect(setup.getByRole('row', { name: /^Breakout/ })).toContainText('too few');
  const emotion = lessons.getByRole('table', { name: 'Emotion tags' });
  await expect(emotion.getByRole('row', { name: /^FOMO/ })).toContainText('worse (q 0.020)');
  const heat = lessons.getByRole('table', { name: 'Mean R by weekday and hour' });
  await expect(heat.getByRole('row', { name: /^Thu/ })).toContainText('−1.00');
  await expect(
    lessons.getByRole('table', { name: 'Paper trades by strategy' }).getByRole('row', {
      name: /^ema-cross/,
    }),
  ).toContainText('1.00%');

  const decisions = journal.getByRole('list', { name: 'Recorded decisions' });
  await expect(decisions.getByRole('listitem')).toHaveCount(2);
  await lessons
    .getByRole('group', { name: 'Emotion' })
    .getByRole('button', { name: 'FOMO' })
    .click();
  await expect(decisions.getByRole('listitem')).toHaveCount(1);
  await expect(decisions).toContainText('lesson aaaaaaaaaaaa');
  await lessons
    .getByRole('group', { name: 'Emotion' })
    .getByRole('button', { name: 'FOMO' })
    .click();
  await expect(decisions.getByRole('listitem')).toHaveCount(2);

  const days = lessons.getByRole('group', { name: 'Results by day' });
  await expect(days).toContainText('November 2026');
  await days.getByRole('button', { name: 'Decisions of 2026-11-19' }).click();
  await expect(decisions.getByRole('listitem')).toHaveCount(1);
  await journal.getByRole('button', { name: 'Clear the day' }).click();
  await expect(decisions.getByRole('listitem')).toHaveCount(2);
  await days.getByRole('button', { name: 'Next month' }).click();
  await expect(days).toContainText('December 2026');
});

test('XY4: a day note from the calendar and from Day note, kept and downloaded', async ({
  page,
}) => {
  // Notes are the shared backend's: start from none (another spec may have left one).
  const held = (await (await page.request.get('/api/journal/days')).json()) as {
    days: { day: string; revision: number }[];
  };
  for (const d of held.days) {
    await page.request.put(`/api/journal/days/${d.day}`, {
      data: { revision: d.revision, text: '' },
    });
  }
  await stubLessons(page);
  await freshStart(page);
  await page
    .getByRole('toolbar', { name: 'Sidebar widgets' })
    .getByRole('button', { name: 'Show trade plan' })
    .click();
  await page.getByRole('tab', { name: 'Journal' }).click();
  const journal = page.getByRole('tabpanel', { name: 'Journal' });
  const days = journal.getByRole('group', { name: 'Results by day' });
  const decisions = journal.getByRole('list', { name: 'Recorded decisions' });
  await expect(decisions.getByRole('listitem')).toHaveCount(2);

  // A day without a result: its note opens under the calendar, the decisions stay.
  const quiet = days.getByRole('button', { name: 'Decisions of 2026-11-03' });
  await quiet.click();
  await expect(decisions.getByRole('listitem')).toHaveCount(2);
  const note = journal.getByRole('group', { name: 'Note of 2026-11-03' });
  await note.getByRole('textbox').fill('Waited for the open.\nNo setup.');
  await note.getByRole('button', { name: 'Save note' }).click();
  await expect(note.getByRole('status')).toHaveText('Saved');
  await expect(quiet).toHaveAttribute('data-noted', 'true');
  await expect(quiet).toHaveAttribute('title', 'Note: Waited for the open.');

  const [download] = await Promise.all([
    page.waitForEvent('download'),
    journal.getByRole('button', { name: 'Download CSV: day notes' }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^journal_notes_\d{4}-\d{2}-\d{2}\.csv$/);

  // Kept in app.db: after a reload the day is still marked, and Day note opens today's.
  await page.reload();
  await page.getByRole('tab', { name: 'Journal' }).click();
  await expect(days.getByRole('button', { name: 'Decisions of 2026-11-03' })).toHaveAttribute(
    'data-noted',
    'true',
  );
  await journal.getByRole('button', { name: 'Day note', exact: true }).click();
  await expect(
    journal.getByRole('group', { name: /^Note of \d{4}-\d{2}-\d{2}$/ }).getByRole('textbox'),
  ).toBeFocused();
});
