import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Journal, JournalDay, JournalDiagram, JournalEntry } from '../api/journal.ts';
import { CALCULATIONS_DEFAULTS } from '../store/calcSettings.ts';
import { useChartStore } from '../store/chartStore.ts';
import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { captureDownloads } from '../test/downloads.ts';
import { renderWithQuery } from '../test/render.tsx';
import { JournalPanel } from './JournalPanel.tsx';
import { JOURNAL_DEFAULTS } from './journalView.ts';
import { localToday } from './lessonsView.ts';

const empty = (n: number): JournalDiagram => ({
  n,
  brier: null,
  brier_constant: null,
  bins: Array.from({ length: 10 }, () => ({
    count: 0,
    forecast: null,
    observed: null,
    low: null,
    high: null,
  })),
});
const GROUP = { decisions: 0, target: 0, stop: 0, neither: 0, not_filled: 0, open: 0, hit: null,
                low: null, high: null, mean_r: null }; // prettier-ignore

function entry(id: string, symbol: string, change: Partial<JournalEntry> = {}): JournalEntry {
  return {
    id,
    decision: {
      time: 1_795_000_000,
      symbol,
      interval: '5m',
      adjusted: true,
      side: 'long',
      entry: 100,
      stop: 99,
      target: 102,
      h: 12,
      flat_by: null,
      immediate: true,
      reference: 100,
      decimals: 2,
      entered: true,
      confidence: 70,
      units: 40,
      note: '',
      odds: null,
      odds_missing: 'not run on this drawing',
      size: { price: 100, units: 25, binding: 'ladder', kelly: null, reward_risk: 2,
              level: 'thin', cap: 0.25, fresh_price: 100, fresh_age_s: 5 }, // prettier-ignore
      check: { passed: false, reasons: [{ code: 'trades', block: true, text: 'Too many' }] },
      regime: { regime: 1, hv_rank: 0.4 },
      session: { minutes_in: 30, minutes_left: 360, note: null },
      setup: null,
      history: null,
      broke: ['block', 'size'],
    },
    outcome: {
      code: 'target',
      both: false,
      fill_time: 1,
      fill_price: 100,
      exit_time: 2,
      exit_price: 102,
      r: 2,
      known_at: 3,
    },
    notes: [],
    void: null,
    tags: [],
    ...change,
  };
}

function journal(): Journal {
  const user = empty(25);
  user.brier = 0.18;
  user.brier_constant = 0.25;
  user.bins[7] = { count: 6, forecast: 0.72, observed: 0.5, low: 0.19, high: 0.81 };
  return {
    entries: [
      entry('a', 'AAPL', { tags: [1, 9] }),
      entry('b', 'MSFT', { outcome: null, tags: [77] }),
    ],
    user,
    paired_user: empty(3),
    model: empty(3),
    broke: { ...GROUP, decisions: 2, target: 1, open: 1, hit: 1, low: 0.21, high: 1, mean_r: 2 },
    kept: GROUP,
    skipped: { ...GROUP, decisions: 3, target: 1, stop: 1, neither: 1, hit: 0.5, low: 0.09,
               high: 0.91, mean_r: 0.4 }, // prettier-ignore
    lessons: {
      decisions: 7,
      tags: [
        { tag: 1, count: 6, tagged: summary(6, 0.25), other: null, p: null, q: null, flag: null },
        { tag: 5, count: 0, tagged: null, other: summary(7, 0.1), p: null, q: null, flag: null },
        { tag: 9, count: 6, tagged: summary(6, -0.5), other: summary(1, 2),
          p: 0.001, q: 0.003, flag: 'worse' }, // prettier-ignore
      ],
      hours: [
        { weekday: 0, hour: 9, count: 1, mean: null },
        { weekday: 3, hour: 15, count: 6, mean: -0.5 },
      ],
      days: [{ day: '2026-11-19', count: 1, total: 2, ids: ['a'] }],
    },
  };
}

function summary(count: number, mean: number) {
  return { count, hits: 2, sided: 4, hit: 0.5, low: 0.15, high: 0.85, mean, total: mean * count };
}

const PAPER = {
  trades: 7,
  strategies: [
    { strategy: 'ema', count: 7, tagged: summary(7, 0.012), other: null, p: null, q: null,
      flag: null }, // prettier-ignore
  ],
};

const TAGS = [
  { id: 1, group: 'setup', name: 'Breakout', uses: 1 },
  { id: 5, group: 'mistake', name: 'Entered early', uses: 0 },
  { id: 9, group: 'emotion', name: 'FOMO', uses: 1 },
];

let calls: { url: string; init?: RequestInit | undefined }[] = [];
let answer: Journal = journal();
/** The daily notes the backend holds (XY4), by day. */
let notes: Map<string, JournalDay> = new Map();

/** PUT /api/journal/days/<day>: saved (empty: deleted, its row kept), as the backend does. */
function putNote(url: string, init: RequestInit): JournalDay {
  const day = url.slice('/api/journal/days/'.length);
  const { text } = JSON.parse(init.body as string) as { text: string };
  const old = notes.get(day);
  if (text.trim() === '' && old === undefined)
    return { day, text: '', revision: 0, updated_at: '' };
  const saved = { day, text: text.trim(), revision: (old?.revision ?? 0) + 1, updated_at: 'now' };
  notes.set(day, saved);
  return saved;
}

beforeEach(() => {
  calls = [];
  answer = journal();
  notes = new Map();
  useChartStore.setState({ symbol: 'AAPL' });
  useSettingsStore.setState({
    journal: JOURNAL_DEFAULTS,
    quant: QUANT_DEFAULTS,
    calculations: CALCULATIONS_DEFAULTS,
  });
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      calls.push({ url, init });
      const body =
        url.startsWith('/api/journal/days/') && init !== undefined
          ? putNote(url, init)
          : init?.method === 'POST' || init?.method === 'PUT'
            ? null
            : url === '/api/journal/days'
              ? { days: [...notes.values()].sort((a, b) => a.day.localeCompare(b.day)) }
              : url === '/api/journal/tags'
                ? TAGS
                : url.startsWith('/api/accounts/lessons')
                  ? PAPER
                  : answer;
      return Promise.resolve(
        new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
      );
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it('asks for a first decision', async () => {
  answer = { ...journal(), entries: [] };
  renderWithQuery(<JournalPanel />);
  expect(await screen.findByText(/No decisions yet/)).toBeInTheDocument();
});

it('reads the journal by the settings and shows Not enough yet under the minimums', async () => {
  useSettingsStore.setState({ journal: { bins: 10, min_bin: 6, min_brier: 30, min_tag: 5 } });
  renderWithQuery(<JournalPanel />);
  const briers = await screen.findByRole('table', { name: 'Brier scores' });
  expect(calls[0]?.url).toMatch(/\/journal\?bins=10&min_bin=6&min_brier=30&confidence=0\.95$/);
  expect(within(briers).getByRole('row', { name: /^You, all/ })).toHaveTextContent(
    /25\s*0\.180\s*0\.250/,
  );
  expect(within(briers).getByRole('row', { name: /^DT11 / })).toHaveTextContent('Not enough yet');
  const bins = screen.getByRole('table', { name: 'Reliability bins' });
  expect(within(bins).getByRole('row', { name: /^70 to 80%/ })).toHaveTextContent(
    '6: 50.00% (19.00% to 81.00%)',
  );
  expect(within(bins).getByRole('row', { name: /^0 to 10%/ })).toHaveTextContent(
    '0: not enough yet',
  );
  expect(screen.getByRole('img', { name: /Your reliability/ })).toBeInTheDocument();
  expect(screen.getByRole('img', { name: /DT11's reliability/ })).toBeInTheDocument();
});

it('shows the rules broken, the decisions and filters to the symbol', async () => {
  renderWithQuery(<JournalPanel />);
  const rules = await screen.findByRole('table', { name: 'Decisions by the rules' });
  expect(within(rules).getByRole('row', { name: /broke a rule/ })).toHaveTextContent(
    '100.00% (21.00% to 100.00%)',
  );
  const list = screen.getByRole('list', { name: 'Recorded decisions' });
  expect(within(list).getAllByRole('listitem')).toHaveLength(2);
  expect(within(list).getByRole('listitem', { name: 'AAPL long' })).toHaveTextContent(
    /Entered against a BLOCK, Larger than the size/,
  );
  expect(within(list).getByRole('listitem', { name: 'MSFT long' })).toHaveTextContent('Open');
  fireEvent.click(screen.getByLabelText('Only AAPL'));
  expect(within(list).getAllByRole('listitem')).toHaveLength(1);
});

it('voids a decision with its reason', async () => {
  renderWithQuery(<JournalPanel />);
  const item = await screen.findByRole('listitem', { name: 'AAPL long' });
  fireEvent.click(within(item).getByRole('button', { name: 'Void it' }));
  fireEvent.change(within(item).getByLabelText(/Why it is void/), {
    target: { value: 'misclick' },
  });
  fireEvent.click(within(item).getByRole('button', { name: 'Void it' }));
  await vi.waitFor(() => {
    expect(calls.some((c) => c.url === '/api/journal/a/void')).toBe(true);
  });
  const post = calls.find((c) => c.url === '/api/journal/a/void');
  expect(JSON.parse(post?.init?.body as string)).toEqual({ text: 'misclick' });
});

it('writes a bin’s edges as they are with 8 bins, not rounded (DT16)', async () => {
  const j = journal();
  j.user.bins = j.user.bins.slice(0, 8);
  j.paired_user.bins = j.paired_user.bins.slice(0, 8);
  j.model.bins = j.model.bins.slice(0, 8);
  answer = j;
  renderWithQuery(<JournalPanel />);
  const bins = await screen.findByRole('table', { name: 'Reliability bins' });
  expect(within(bins).getByRole('row', { name: /^0 to 12\.50%/ })).toBeInTheDocument();
  expect(within(bins).getByRole('row', { name: /^12\.50 to 25%/ })).toBeInTheDocument();
});

it('shows a decision’s tags and filters the list by one (LP3)', async () => {
  renderWithQuery(<JournalPanel />);
  const item = await screen.findByRole('listitem', { name: 'AAPL long' });
  await vi.waitFor(() => {
    expect(item).toHaveTextContent(/Tags:\s*BreakoutFOMO/);
  });
  const list = screen.getByRole('list', { name: 'Recorded decisions' });
  fireEvent.change(screen.getByLabelText('Tag'), { target: { value: '9' } });
  expect(within(list).getAllByRole('listitem')).toHaveLength(1);
  fireEvent.change(screen.getByLabelText('Tag'), { target: { value: '5' } });
  expect(screen.getByText('No decision matches.')).toBeInTheDocument();
});

it('edits a decision’s tags and saves them at once (LP3)', async () => {
  renderWithQuery(<JournalPanel />);
  const item = await screen.findByRole('listitem', { name: 'MSFT long' });
  fireEvent.click(within(item).getByRole('button', { name: 'Edit tags' }));
  const picker = within(item).getByRole('group', { name: 'Tags of this decision' });
  fireEvent.click(await within(picker).findByLabelText('Entered early'));
  fireEvent.click(within(item).getByRole('button', { name: 'Save tags' }));
  await vi.waitFor(() => {
    expect(calls.some((c) => c.url === '/api/journal/b/tags')).toBe(true);
  });
  const put = calls.find((c) => c.url === '/api/journal/b/tags');
  expect(put?.init?.method).toBe('PUT');
  expect(JSON.parse(put?.init?.body as string)).toEqual({ tags: [5] });
});

it('shows no Tags line for a tag deleted since (LP3)', async () => {
  renderWithQuery(<JournalPanel />);
  const item = await screen.findByRole('listitem', { name: 'MSFT long' });
  await screen.findByText(/Tags:/);
  expect(item).not.toHaveTextContent('Tags:');
});

it('shows the lessons: too few under the minimum, worse only through the family (LP4)', async () => {
  renderWithQuery(<JournalPanel />);
  const lessons = await screen.findByRole('region', { name: 'Lessons' });
  expect(lessons).toHaveTextContent('7 entered decisions closed with an R');
  const setup = await within(lessons).findByRole('table', { name: 'Setup tags' });
  expect(within(setup).getByRole('row', { name: /^Breakout/ })).toHaveTextContent(
    /6\s*50\.00%15\.00% to 85\.00%\s*0\.25\s*1\.50\s*too few\s*not tested/, // the interval under it
  );
  const mistake = within(lessons).getByRole('table', { name: 'Mistake tags' });
  expect(within(mistake).getByRole('row', { name: /^Entered early/ })).toHaveTextContent(
    /too few\s*7, 0\.10/,
  );
  const emotion = within(lessons).getByRole('table', { name: 'Emotion tags' });
  expect(within(emotion).getByRole('row', { name: /^FOMO/ })).toHaveTextContent(
    /−0\.50\s*−3\.00\s*1, 2\.00\s*worse \(q 0\.003\)/,
  );
  expect(lessons).toHaveTextContent(
    '3 skipped decisions, apart from the rest: target first 50.00%',
  );
  const heat = within(lessons).getByRole('table', { name: 'Mean R by weekday and hour' });
  expect(within(heat).getByRole('row', { name: /^Mon/ })).toHaveTextContent('too few');
  expect(within(heat).getByRole('row', { name: /^Thu/ })).toHaveTextContent('−0.50');
  expect(within(lessons).getByText('November 2026')).toBeInTheDocument();
  const paper = await within(lessons).findByRole('table', { name: 'Paper trades by strategy' });
  expect(within(paper).getByRole('row', { name: /^ema/ })).toHaveTextContent(/7\s*50\.00%.*1\.20%/);
});

it('a tag’s row and a day of the lessons filter the decisions (LP4)', async () => {
  renderWithQuery(<JournalPanel />);
  const lessons = await screen.findByRole('region', { name: 'Lessons' });
  const list = screen.getByRole('list', { name: 'Recorded decisions' });
  const fomo = await within(lessons).findByRole('button', { name: 'FOMO' });
  fireEvent.click(fomo);
  expect(fomo).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByLabelText('Tag')).toHaveValue('9');
  expect(within(list).getAllByRole('listitem')).toHaveLength(1);
  fireEvent.click(fomo); // again: any tag
  expect(screen.getByLabelText('Tag')).toHaveValue('');
  expect(within(list).getAllByRole('listitem')).toHaveLength(2);
  fireEvent.click(within(lessons).getByRole('button', { name: 'Decisions of 2026-11-19' }));
  expect(within(list).getAllByRole('listitem')).toHaveLength(1);
  expect(within(list).getByRole('listitem', { name: 'AAPL long' })).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Clear the day' }));
  expect(within(list).getAllByRole('listitem')).toHaveLength(2);
  fireEvent.click(within(lessons).getByRole('button', { name: 'Previous month' }));
  expect(within(lessons).getByText('October 2026')).toBeInTheDocument();
  // A day without a result is a button too (its note, XY4), with no total R.
  const quiet = within(lessons).getByRole('button', { name: 'Decisions of 2026-10-01' });
  expect(quiet).toHaveTextContent(/^1$/);
});

it('sends the lessons’ settings only when they are not the default (LP4)', async () => {
  useSettingsStore.setState((s) => ({
    journal: { ...JOURNAL_DEFAULTS, min_tag: 8 },
    quant: { ...s.quant, fdr_q: 0.05 },
    calculations: { ...s.calculations, seed: 4 },
  }));
  renderWithQuery(<JournalPanel />);
  await screen.findByRole('region', { name: 'Lessons' });
  expect(calls[0]?.url).toMatch(
    /\/journal\?bins=10&min_bin=5&min_brier=20&confidence=0\.95&min_tag=8&q=0\.05&seed=4$/,
  );
  await vi.waitFor(() => {
    expect(
      calls.some((c) => c.url === '/api/accounts/lessons?confidence=0.95&min_tag=8&q=0.05&seed=4'),
    ).toBe(true);
  });
});

it('downloads the decisions as listed, with their tags by group', async () => {
  const user = userEvent.setup();
  const files = captureDownloads();
  renderWithQuery(<JournalPanel />);
  await screen.findByRole('list', { name: 'Recorded decisions' });
  await waitFor(() => {
    expect(screen.getByRole('option', { name: 'FOMO' })).toBeInTheDocument();
  });
  fireEvent.change(screen.getByLabelText('Tag'), { target: { value: '9' } });
  await user.click(screen.getByRole('button', { name: 'Download CSV: decisions' }));
  files.restore();
  expect(files.names()).toEqual([expect.stringMatching(/^journal_\d{4}-\d{2}-\d{2}\.csv$/)]);
  const lines = (await files.text(0)).split('\r\n');
  expect(lines[0]?.split(',').slice(-4)).toEqual([
    'setup_tags',
    'mistake_tags',
    'emotion_tags',
    'exchange_tz',
  ]);
  // Nothing listed: no file to offer.
  fireEvent.change(screen.getByLabelText('Tag'), { target: { value: '5' } });
  expect(screen.queryByRole('button', { name: 'Download CSV: decisions' })).toBeNull();
  // Only the decision the tag filter shows: AAPL's, tagged Breakout and FOMO.
  expect(lines.slice(1, -1)).toHaveLength(1);
  expect(lines[1]).toMatch(/^2026-11-18T\d\d:\d\d:\d\dZ,AAPL,.*,Breakout,,FOMO,$/);
});

describe('the daily note (XY4)', () => {
  const noteBox = (day: string) =>
    within(screen.getByRole('group', { name: `Note of ${day}` })).getByRole('textbox');

  it('opens any day from the calendar, saves it and marks the day', async () => {
    const user = userEvent.setup();
    renderWithQuery(<JournalPanel />);
    const lessons = await screen.findByRole('region', { name: 'Lessons' });
    const list = screen.getByRole('list', { name: 'Recorded decisions' });
    // A day without a result opens its note and filters nothing.
    await user.click(within(lessons).getByRole('button', { name: 'Decisions of 2026-11-03' }));
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(screen.queryByRole('button', { name: 'Clear the day' })).toBeNull();
    await user.type(noteBox('2026-11-03'), 'Quiet day.{Enter}No trades.');
    await user.click(screen.getByRole('button', { name: 'Save note' }));
    expect(await screen.findByText('Saved')).toBeInTheDocument();
    const put = calls.find((c) => c.init?.method === 'PUT');
    expect(put?.url).toBe('/api/journal/days/2026-11-03');
    expect(JSON.parse(put?.init?.body as string)).toEqual({
      revision: 0,
      text: 'Quiet day.\nNo trades.',
    });
    const day = within(lessons).getByRole('button', { name: 'Decisions of 2026-11-03' });
    await waitFor(() => {
      expect(day).toHaveAttribute('data-noted', 'true');
    });
    expect(day).toHaveAttribute('title', 'Note: Quiet day.');
    // A day with a result filters the decisions as before, and opens its own note.
    await user.click(within(lessons).getByRole('button', { name: 'Decisions of 2026-11-19' }));
    expect(within(list).getAllByRole('listitem')).toHaveLength(1);
    expect(noteBox('2026-11-19')).toHaveValue('');
  });

  it('edits a saved note on its revision and deletes it saved empty', async () => {
    notes.set('2026-11-19', { day: '2026-11-19', text: 'Old', revision: 3, updated_at: 'x' });
    const user = userEvent.setup();
    renderWithQuery(<JournalPanel />);
    const lessons = await screen.findByRole('region', { name: 'Lessons' });
    const day = within(lessons).getByRole('button', { name: 'Decisions of 2026-11-19' });
    await waitFor(() => {
      expect(day).toHaveAttribute('title', '1 decisions\nNote: Old');
    });
    await user.click(day);
    const box = noteBox('2026-11-19');
    expect(box).toHaveValue('Old');
    expect(screen.getByRole('button', { name: 'Save note' })).toBeDisabled();
    await user.clear(box);
    await user.click(screen.getByRole('button', { name: 'Save note' }));
    expect(await screen.findByText('Deleted')).toBeInTheDocument();
    const put = calls.find((c) => c.init?.method === 'PUT');
    expect(JSON.parse(put?.init?.body as string)).toEqual({ revision: 3, text: '' });
    await waitFor(() => {
      expect(day).not.toHaveAttribute('data-noted');
    });
  });

  it('a pick in the calendar after Day note keeps the focus on the calendar', async () => {
    const user = userEvent.setup();
    renderWithQuery(<JournalPanel />);
    const lessons = await screen.findByRole('region', { name: 'Lessons' });
    await user.click(screen.getByRole('button', { name: 'Day note' }));
    expect(screen.getByRole('button', { name: 'Open the day’s page' })).toBeInTheDocument();
    expect(noteBox(localToday())).toHaveFocus();
    await user.click(within(lessons).getByRole('button', { name: 'Previous month' }));
    const day = within(lessons).getAllByRole('button', {
      name: /^Decisions of /,
    })[4] as HTMLElement;
    await user.click(day);
    expect(day).toHaveFocus();
  });

  it('unpicking a day leaves the month the user moved to', async () => {
    const user = userEvent.setup();
    renderWithQuery(<JournalPanel />);
    const lessons = await screen.findByRole('region', { name: 'Lessons' });
    await user.click(within(lessons).getByRole('button', { name: 'Decisions of 2026-11-19' }));
    await user.click(within(lessons).getByRole('button', { name: 'Previous month' }));
    const oct = within(lessons).getByRole('button', { name: 'Decisions of 2026-10-01' });
    await user.click(oct);
    await user.click(oct); // again: unpicked
    expect(within(lessons).getByText('October 2026')).toBeInTheDocument();
  });

  it('the Day note button opens today’s note, also before any decision', async () => {
    answer = { ...journal(), entries: [] };
    const user = userEvent.setup();
    renderWithQuery(<JournalPanel />);
    await screen.findByText(/No decisions yet/);
    await user.click(screen.getByRole('button', { name: 'Day note' }));
    expect(noteBox(localToday())).toHaveFocus();
  });

  it('downloads the notes as a file of their own', async () => {
    notes.set('2026-11-19', { day: '2026-11-19', text: 'Two\nlines, "quoted"', revision: 1,
                               updated_at: '2026-11-19T20:00:00Z' }); // prettier-ignore
    const user = userEvent.setup();
    const files = captureDownloads();
    renderWithQuery(<JournalPanel />);
    await user.click(await screen.findByRole('button', { name: 'Download CSV: day notes' }));
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(/^journal_notes_\d{4}-\d{2}-\d{2}\.csv$/),
    ]);
    expect(await files.text(0)).toContain(
      'day,note,updated_at\r\n2026-11-19,"Two\nlines, ""quoted""",2026-11-19T20:00:00Z\r\n',
    );
  });
});
