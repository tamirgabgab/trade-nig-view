import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { DemoDay, DemoStep } from '../api/demo.ts';
import { useUnsaved, type Mark, type MarkChange } from '../api/marks.ts';
import { DEMO_DEFAULTS, toggleDemo, useDemoStore } from '../store/demoStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { DemoWindow } from './DemoWindow.tsx';
import { groupsOf, reportText } from './demoView.ts';

const step = (number: number, tag: string, rest: Partial<DemoStep> = {}): DemoStep => ({
  id: `${String(number)} [${tag}]`,
  number,
  tag,
  kind: 'manual',
  due: null,
  phase: tag.replace(/\d+$/, ''),
  track: '',
  text: `צעד **${String(number)}** של בדיקה`,
  ...rest,
});
const STEPS = [
  step(109, 'AG8'),
  step(246, 'UX5', { kind: 'interface' }),
  step(1558, 'XY17', { kind: 'demo_day' }),
  step(1701, 'AG9'),
  step(1979, 'RM', { due: '31/12' }),
];
const DAY: DemoDay = {
  running: false,
  failed: false,
  at: 1_797_000_000,
  total: 3,
  lines: [
    { verdict: 'PASS', step: '2 [M0]', text: 'backups: the newest is from today', seconds: 1 },
    { verdict: 'FAIL', step: '1558 [XY17]', text: 'one number: they differ', seconds: 2 },
    { verdict: 'SKIP', step: '65 [AG4]', text: 'a running account: none', seconds: 0 },
  ],
};

let marks: Mark[] = [];
let sent: (MarkChange & { id: string })[] = [];
let day = DAY;
let methods: string[] = [];
let down = 0; // how many saves find no server
let refused = 0; // how many saves the server fails
let reads = 0;
let read = (of: Mark[]) => Promise.resolve(jsonResponse(of));

beforeEach(() => {
  marks = [];
  sent = [];
  methods = [];
  day = DAY;
  down = 0;
  refused = 0;
  reads = 0;
  useUnsaved.setState({ changes: new Map(), error: null });
  read = (of) => Promise.resolve(jsonResponse(of));
  useDemoStore.setState({ ...DEMO_DEFAULTS, open: true });
  useSettingsStore.setState(useSettingsStore.getInitialState());
  stubApi({
    '/api/demo/steps': { body: STEPS },
    '/api/demo/day': (_url, init) => {
      const method = init?.method ?? 'GET';
      if (method !== 'GET') methods.push(method);
      if (method === 'DELETE') day = { ...day, running: false };
      if (method === 'POST') day = { ...DAY, running: true, lines: DAY.lines.slice(0, 1) };
      return Promise.resolve(jsonResponse(day));
    },
    '/api/marks': (_url, init) => {
      if (init?.method !== 'PATCH') {
        reads += 1;
        return read(marks);
      }
      if (down > 0) {
        down -= 1;
        return Promise.reject(new TypeError('Failed to fetch'));
      }
      if (refused > 0) {
        refused -= 1;
        return Promise.resolve(jsonResponse({ detail: 'The database is locked' }, 500));
      }
      const change = JSON.parse(init.body as string) as MarkChange & { id: string };
      sent.push(change);
      const { id } = change;
      const kept = marks.find((m) => m.id === id) ?? { id, result: null, note: '', at: 1 };
      marks = [...marks.filter((m) => m.id !== id), { ...kept, ...change }];
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
});

const open = async (phase: string | RegExp) => {
  await userEvent.click(await screen.findByText(phase));
};

describe('the demo window (DC1)', () => {
  it('opens on the steps only the user can check, those with a last day first', async () => {
    renderWithQuery(<DemoWindow />);
    await screen.findByText('With a last day');
    const phases = [...document.querySelectorAll('summary')].map((s) => s.textContent);
    expect(phases).toEqual(['With a last day 0 of 1 marked', 'Phase AG 0 of 2 marked']);
    await open('With a last day');
    const row = screen.getByRole('listitem', { name: 'Step 1979 [RM]' });
    expect(within(row).getByText('By 31/12')).toBeInTheDocument();
    expect(row.querySelector('[dir="rtl"][lang="he"] strong')).toHaveTextContent('1979');
    await userEvent.selectOptions(screen.getByLabelText('Which steps'), 'interface');
    expect(screen.getByText('Phase UX')).toBeInTheDocument();
    expect(screen.queryByText('Phase AG')).toBeNull();
  });

  it('keeps a result with its note, takes it off again, and hides the marked', async () => {
    renderWithQuery(<DemoWindow />);
    await open('Phase AG');
    const row = screen.getByRole('listitem', { name: 'Step 109 [AG8]' });
    await userEvent.click(within(row).getByRole('button', { name: 'Add a note' }));
    await userEvent.type(within(row).getByLabelText('Note'), 'לא נפתח');
    // The note is saved as its field is left, by the click that picks the result.
    await userEvent.click(within(row).getByRole('button', { name: 'Failed' }));
    await waitFor(() => {
      expect(sent).toEqual([
        { id: '109 [AG8]', note: 'לא נפתח' },
        { id: '109 [AG8]', result: 'failed' },
      ]);
    });
    expect(within(row).getByRole('button', { name: 'Failed' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(screen.getByText('Phase AG').textContent).toBe('Phase AG 1 of 2 marked');
    await userEvent.click(screen.getByLabelText('Hide the marked'));
    expect(screen.queryByRole('listitem', { name: 'Step 109 [AG8]' })).toBeNull();
    await userEvent.click(screen.getByLabelText('Hide the marked'));
    const again = screen.getByRole('listitem', { name: 'Step 109 [AG8]' });
    await userEvent.click(within(again).getByRole('button', { name: 'Failed' }));
    await waitFor(() => {
      expect(sent.at(-1)).toEqual({ id: '109 [AG8]', result: null });
    });
    expect(within(again).getByLabelText('Note')).toHaveValue('לא נפתח');
  });

  it('lets nothing be marked until the marks are read, as a note may be there', async () => {
    read = () => new Promise(() => undefined);
    renderWithQuery(<DemoWindow />);
    await open('Phase AG');
    const row = screen.getByRole('listitem', { name: 'Step 109 [AG8]' });
    for (const name of ['Passed', 'Failed', 'Add a note'])
      expect(within(row).getByRole('button', { name })).toBeDisabled();
  });

  it('keeps a note on the screen while the server is down, and sends it when it answers', async () => {
    down = 1;
    renderWithQuery(<DemoWindow />);
    await open('Phase AG');
    const row = screen.getByRole('listitem', { name: 'Step 109 [AG8]' });
    await userEvent.click(within(row).getByRole('button', { name: 'Add a note' }));
    await userEvent.type(within(row).getByLabelText('Note'), 'long');
    await userEvent.tab();
    expect(sent).toEqual([]);
    expect(within(row).getByLabelText('Note')).toHaveValue('long');
    await waitFor(
      () => {
        expect(sent).toEqual([{ id: '109 [AG8]', note: 'long' }]);
      },
      { timeout: 4000 },
    );
  });

  it('sends a note the server failed to save with the next change of its step', async () => {
    refused = 1;
    renderWithQuery(<DemoWindow />);
    await open('Phase AG');
    const row = screen.getByRole('listitem', { name: 'Step 109 [AG8]' });
    await userEvent.click(within(row).getByRole('button', { name: 'Add a note' }));
    await userEvent.type(within(row).getByLabelText('Note'), 'long');
    await userEvent.tab();
    await screen.findByText('The database is locked');
    // Another step's change, and the read after it, neither hides the error nor takes the note off
    // the screen.
    const other = screen.getByRole('listitem', { name: 'Step 1701 [AG9]' });
    await userEvent.click(within(other).getByRole('button', { name: 'Passed' }));
    await waitFor(() => {
      expect(sent).toEqual([{ id: '1701 [AG9]', result: 'passed' }]);
    });
    await waitFor(() => {
      expect(reads).toBe(2);
    });
    await new Promise((read) => setTimeout(read, 20)); // what it read is on the screen
    expect(screen.getByText('The database is locked')).toBeInTheDocument();
    expect(within(row).getByLabelText('Note')).toHaveValue('long');
    await userEvent.click(within(row).getByRole('button', { name: 'Failed' }));
    await waitFor(() => {
      expect(sent.at(-1)).toEqual({ id: '109 [AG8]', note: 'long', result: 'failed' });
    });
    await waitFor(() => {
      expect(screen.queryByText('The database is locked')).toBeNull();
    });
  });

  it('runs the demo day, shows how far it is, and its verdict beside its step', async () => {
    renderWithQuery(<DemoWindow />);
    await screen.findByText(/Demo day: 1 PASS, 1 FAIL, 1 SKIP/);
    await userEvent.selectOptions(screen.getByLabelText('Which steps'), 'demo_day');
    await open('Phase XY');
    const row = screen.getByRole('listitem', { name: 'Step 1558 [XY17]' });
    expect(within(row).getByText('FAIL')).toBeInTheDocument();
    expect(within(row).getByText('one number: they differ')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Run the demo day' }));
    await screen.findByText('Demo day: 1 of 3 checks done…');
    await userEvent.click(screen.getByRole('button', { name: 'Stop the demo day' }));
    await waitFor(() => {
      expect(methods).toEqual(['POST', 'DELETE']);
    });
    await screen.findByText(/1 PASS, 0 FAIL, 0 SKIP, stopped after 1 of 3 checks/);
  });

  it('shows the report before it is copied, without the notes when asked', async () => {
    marks = [
      { id: '1979 [RM]', result: 'failed', note: 'העמלה\nאחרת', at: 1 },
      { id: '109 [AG8]', result: 'passed', note: '', at: 2 },
      { id: '9 [OLD]', result: 'passed', note: 'a step that closed', at: 3 },
    ];
    const user = userEvent.setup();
    renderWithQuery(<DemoWindow />);
    await user.click(await screen.findByRole('button', { name: 'Report' }));
    const preview = screen.getByLabelText('The report');
    await waitFor(() => {
      expect(preview).toHaveTextContent('1 passed, 1 failed, of 5 open steps.');
    });
    expect(preview).toHaveTextContent('- 1979 [RM]: העמלה / אחרת');
    expect(preview).toHaveTextContent('- FAIL 1558 [XY17]: one number: they differ');
    expect(preview).not.toHaveTextContent('OLD');
    await user.click(screen.getByLabelText('Include my notes'));
    expect(preview).toHaveTextContent('- 1979 [RM]');
    expect(preview).not.toHaveTextContent('העמלה');
    await user.click(screen.getByRole('button', { name: 'Copy the report' }));
    expect(await navigator.clipboard.readText()).toBe(preview.textContent);
  });

  it('moves with the arrows on its handle, folds and closes', async () => {
    useDemoStore.setState({ left: 100, top: 100 });
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue(
      new DOMRect(100, 100, 420, 300),
    );
    renderWithQuery(<DemoWindow />);
    screen.getByRole('button', { name: 'Move the window' }).focus();
    await userEvent.keyboard('{ArrowRight}{ArrowDown}');
    expect(useDemoStore.getState()).toMatchObject({ left: 100, top: 124 }); // from where it is
    await userEvent.click(screen.getByRole('button', { name: 'Fold the window' }));
    expect(screen.queryByLabelText('Which steps')).toBeNull();
    toggleDemo(); // folded: unfolds rather than closes
    expect(useDemoStore.getState()).toMatchObject({ open: true, small: false });
    await userEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(useDemoStore.getState().open).toBe(false);
  });
});

describe('the report', () => {
  it('says a note with no result, and nothing of a demo day that never ran', () => {
    const noted: Mark = { id: '109 [AG8]', result: null, note: 'later', at: 1 };
    const none: DemoDay = { running: false, failed: false, at: null, total: null, lines: [] };
    const text = (notes: boolean) =>
      reportText(STEPS, new Map([[noted.id, noted]]), none, notes, () => 'now');
    expect(text(true)).toBe(
      'ChartLab demo report, now: 0 passed, 0 failed, of 5 open steps.\n\n' +
        'A note, no result yet:\n- 109 [AG8]: later',
    );
    expect(text(false)).toBe('ChartLab demo report, now: 0 passed, 0 failed, of 5 open steps.');
  });

  it('puts a step with no phase under Other', () => {
    expect(groupsOf([step(3000, '', { phase: '' })]).map((g) => g.name)).toEqual(['Other']);
  });
});
