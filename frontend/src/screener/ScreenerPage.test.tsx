import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { SavedScreen, ScreenResult } from '../api/screens.ts';
import { setSymbolNames } from '../components/symbolName.ts';
import { captureDownloads } from '../test/downloads.ts';
import { INDICATORS, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useJobStore } from '../store/jobStore.ts';
import { openScreen, useScreenerDraft } from '../store/screenerDraftStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { READY_SCREENS } from './readyScreens.ts';
import { ScreenerPage } from './ScreenerPage.tsx';
import { fromFilters, toFilters, type Group } from './screenDraft.ts';

const FIELDS = {
  fields: [
    { id: 'price', label: 'Price', kind: 'price', description: '' },
    { id: 'change_pct', label: 'Change %', kind: 'pct', description: '' },
    { id: 'regime', label: 'Regime', kind: 'label', description: '' },
  ],
  sectors: ['Information Technology', 'No sector'],
  regimes: ['reversion', 'random', 'trend'],
};

const RESULT: ScreenResult = {
  computed_at: '2026-12-13T10:00:00Z',
  columns: [
    { key: 'price', label: 'Price', kind: 'price' },
    { key: 'change_pct', label: 'Change %', kind: 'pct' },
  ],
  rows: [
    { symbol: 'AAPL', time: '2026-11-20', decimals: 4, values: { price: 23.56, change_pct: 0.77 } },
    { symbol: 'MSFT', time: '2026-11-20', decimals: 2, values: { price: 410.2, change_pct: 1.5 } },
    { symbol: 'NVDA', time: '2026-11-20', decimals: 2, values: { price: 120, change_pct: null } },
  ],
  left_out: [
    { symbol: 'BTC-USD', reason: 'too young: SMA 1000 needs 1000 daily bars, it has 800' },
  ],
  failed: 4,
  total: 8,
  partial: false,
};

const SAVED: SavedScreen = {
  name: 'Movers',
  revision: 2,
  updated_at: '2026-12-13T09:00:00Z',
  filters: {
    indicators: [],
    groups: [
      {
        op: 'or',
        rows: [{ left: { field: 'change_pct', ago: 0 }, op: 'gt', right: { value: 1, ago: 0 } }],
      },
    ],
  },
  source: { watchlist: 'Default' },
  result: RESULT,
};

const sent: { path: string; method: string; body: unknown }[] = [];
let screens: SavedScreen[] = [];
let polls = 0;

function routes(more: Parameters<typeof stubApi>[0] = {}) {
  const body = (init?: RequestInit) =>
    typeof init?.body === 'string' ? (JSON.parse(init.body) as unknown) : null;
  stubApi({
    '/api/indicators': { body: INDICATORS },
    '/api/screens/fields': { body: FIELDS },
    '/api/screens': () => jsonResponse({ screens }),
    '/api/screens/run': (_url, init) => {
      sent.push({ path: 'run', method: 'POST', body: body(init) });
      return jsonResponse({ id: 'job', state: 'running', done_pct: 0, left_seconds: null });
    },
    '/api/planner/jobs/job': (_url, init) => {
      if (init?.method === 'DELETE') {
        sent.push({ path: 'stop', method: 'DELETE', body: null });
        return Promise.resolve(new Response(null, { status: 204 }));
      }
      polls += 1;
      const done = polls > 1;
      return jsonResponse({
        id: 'job',
        state: done ? 'done' : 'running',
        done_pct: done ? 100 : 40,
        left_seconds: 1,
      });
    },
    '/api/screens/jobs/job': { body: RESULT },
    '/api/screens/Movers': (_url, init) => {
      sent.push({ path: 'Movers', method: init?.method ?? 'GET', body: body(init) });
      return init?.method === 'DELETE'
        ? Promise.resolve(new Response(null, { status: 204 }))
        : jsonResponse({ ...SAVED, revision: 3, result: null });
    },
    '/api/screens/Movers/rename': (_url, init) => {
      sent.push({ path: 'Movers/rename', method: 'POST', body: body(init) });
      const detail = "'Gappers' already exists"; // saved in another window meanwhile
      return jsonResponse(
        { title: 'Conflict', status: 409, detail, code: 'revision_conflict' },
        409,
      );
    },
    '/api/watchlists/Default': (_url, init) => {
      const saved = body(init) as { sections: unknown[] };
      sent.push({ path: 'watchlist', method: 'PUT', body: saved });
      return jsonResponse({ name: 'Default', revision: 1, updated_at: '', ...saved });
    },
    '/api/screens/import': (_url, init) => {
      sent.push({ path: 'import', method: 'POST', body: body(init) });
      return jsonResponse({ screens: [SAVED] });
    },
    ...more,
  });
}

/** Picks an item of the header's `⋯` menu. */
async function pick(user: ReturnType<typeof userEvent.setup>, name: string) {
  await user.click(screen.getByRole('button', { name: 'Saved screen actions' }));
  await user.click(screen.getByRole('menuitem', { name }));
}

beforeEach(() => {
  sent.length = 0;
  screens = [];
  polls = 0;
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  useJobStore.setState(useJobStore.getInitialState());
  useScreenerDraft.setState(useScreenerDraft.getInitialState());
  routes();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('screenDraft', () => {
  it('numbers each indicator once and reads its filters back', () => {
    const ema = {
      kind: 'indicator' as const,
      id: 'ema',
      params: { length: 20 },
      output: 'ma',
      interval: '1W' as const,
    };
    const groups: Group[] = [
      {
        op: 'xor',
        rows: [{ left: { kind: 'field', field: 'price' }, op: 'crosses_above', right: ema }],
      },
      {
        op: 'and',
        rows: [{ left: ema, op: 'gt', right: { kind: 'field', field: 'price', ago: 1 } }],
      },
    ];
    const filters = toFilters(groups);
    expect(filters.indicators).toEqual([{ id: 'ema', params: { length: 20 }, interval: '1W' }]);
    expect(filters.groups?.[0]?.rows[0]?.right).toEqual({ indicator: 0, output: 'ma', ago: 0 });
    expect(filters.groups?.[1]?.rows[0]?.right).toEqual({ field: 'price', ago: 1 });
    expect(fromFilters(filters)).toEqual([
      { ...groups[0], rows: [{ ...groups[0]?.rows[0], left: { kind: 'field', field: 'price' } }] },
      groups[1],
    ]);
  });
});

describe('ScreenerPage', () => {
  it('builds groups of rows and runs them, then sorts, opens a chart and adds to the watchlist', async () => {
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findAllByRole('option', { name: 'Change %' });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Group 1 operator' }), 'or');
    await user.click(screen.getByRole('button', { name: 'Add row' }));
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1.2: left' }), 'Regime');
    await user.click(screen.getByRole('button', { name: 'Add group' }));
    expect(screen.getByRole('group', { name: 'Group 2' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Remove group 2' }));
    await user.click(screen.getByRole('button', { name: 'Run screen' }));
    await screen.findByRole('table', { name: 'Screen results' }, { timeout: 3000 });
    expect(sent[0]?.body).toEqual({
      filters: {
        indicators: [],
        groups: [
          {
            op: 'or',
            rows: [
              { left: { field: 'change_pct', ago: 0 }, op: 'gt', right: { value: 0, ago: 0 } },
              { left: { field: 'regime', ago: 0 }, op: 'eq', right: { value: -1, ago: 0 } },
            ],
          },
        ],
      },
      source: { universe: 'trading' },
      name: null,
    });
    expect(screen.getByText(/3 of 8 symbols pass; 4 do not; 1 left out/)).toBeInTheDocument();
    expect(screen.getByText(/BTC-USD/).closest('li')).toHaveTextContent('too young: SMA 1000');
    const table = screen.getByRole('table', { name: 'Screen results' });
    const symbols = () =>
      within(table)
        .getAllByRole('rowheader')
        .map((c) => c.textContent);
    await user.click(within(table).getByRole('button', { name: 'Change %' }));
    expect(symbols()).toEqual(['AAPL', 'MSFT', 'NVDA']); // an empty value last
    await user.click(within(table).getByRole('button', { name: 'Change % ▲' }));
    expect(symbols()).toEqual(['MSFT', 'AAPL', 'NVDA']);
    await user.click(screen.getByRole('button', { name: 'Add to Default' }));
    expect(useUiStore.getState().toast?.message).toMatch(/^Added \d symbols to Default/);
    await waitFor(() => {
      expect(sent.at(-1)?.path).toBe('watchlist');
    });
    const added = (sent.at(-1)?.body as { sections: { symbols: string[] }[] }).sections;
    expect(added.flatMap((x) => x.symbols)).toEqual(
      expect.arrayContaining(['AAPL', 'MSFT', 'NVDA']),
    );
    await user.click(within(table).getByRole('button', { name: 'MSFT' }));
    expect(useChartStore.getState().symbol).toBe('MSFT');
    expect(useUiStore.getState().view).toBe('chart');
  });

  it('stops a run and keeps what it reached', async () => {
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findAllByRole('option', { name: 'Change %' });
    await user.click(screen.getByRole('button', { name: 'Run screen' }));
    await user.click(await screen.findByRole('button', { name: /^Stop/ }));
    await screen.findByRole('table', { name: 'Screen results' }, { timeout: 3000 });
    expect(sent.map((s) => s.path)).toEqual(['run', 'stop']);
  });

  it('drops a run started before rows were loaded from outside (XY10)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findAllByRole('option', { name: 'Change %' });
    await user.click(screen.getByRole('button', { name: 'Run screen' }));
    await screen.findByRole('button', { name: /^Stop/ });
    act(() => {
      const { groups, source } = useScreenerDraft.getState();
      useScreenerDraft.getState().load(groups, source); // a chat proposal's rows
    });
    await waitFor(
      () => {
        expect(screen.queryByRole('button', { name: /^Stop/ })).toBeNull();
      },
      { timeout: 3000 },
    );
    expect(screen.queryByRole('table', { name: 'Screen results' })).toBeNull();
    expect(sent.map((x) => x.path)).toEqual(['run', 'stop']); // the old run was stopped
    expect(useUiStore.getState().toast?.message ?? '').not.toMatch(/pass/);
  });

  it('fills the rows of a ready-made screen, runs nothing, and Undo puts the last back (UI2)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    const { groups } = useScreenerDraft.getState();
    const from = await screen.findByRole('group', { name: 'Start from' });
    expect(within(from).getAllByRole('button')).toHaveLength(READY_SCREENS.length);
    for (const ready of READY_SCREENS) {
      await user.click(within(from).getByRole('button', { name: ready.name }));
      expect(useScreenerDraft.getState().groups).toEqual(ready.groups);
      act(() => {
        useUiStore.getState().toast?.action?.run();
      });
      expect(useScreenerDraft.getState().groups).toBe(groups);
    }
    expect(sent.filter((s) => s.path === 'run')).toEqual([]);
  });

  it('downloads the results in the order shown and the symbols left out, named by the screen', async () => {
    screens = [SAVED];
    const user = userEvent.setup();
    const files = captureDownloads();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findByRole('option', { name: 'Movers' });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Saved screens' }), 'Movers');
    // A name typed but not saved or run does not name Movers' result.
    await user.type(screen.getByRole('textbox', { name: 'Screen name' }), ' later');
    const table = screen.getByRole('table', { name: 'Screen results' });
    await user.click(within(table).getByRole('button', { name: 'Change %' }));
    await user.click(within(table).getByRole('button', { name: 'Change % ▲' }));
    await user.click(screen.getByRole('button', { name: 'Download CSV: screen results' }));
    await user.click(screen.getByRole('button', { name: 'Download CSV: symbols left out' }));
    files.restore();
    expect(files.names()).toEqual([
      expect.stringMatching(/^screener_Movers_\d{4}-\d{2}-\d{2}\.csv$/),
      expect.stringMatching(/^screener_Movers_left-out_\d{4}-\d{2}-\d{2}\.csv$/),
    ]);
    expect(await files.text(0)).toBe(
      [
        'symbol,last_bar,Price (price),Change % (change_pct)',
        'MSFT,2026-11-20,410.2,1.5',
        'AAPL,2026-11-20,23.56,0.77',
        'NVDA,2026-11-20,120,',
        '',
      ].join('\r\n'),
    );
    // The reason holds a comma: the cell is quoted.
    expect(await files.text(1)).toBe(
      'symbol,reason\r\nBTC-USD,"too young: SMA 1000 needs 1000 daily bars, it has 800"\r\n',
    );
  });

  it('loads a saved screen with its last result, saves, and deletes with Undo', async () => {
    screens = [SAVED];
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findByRole('option', { name: 'Movers' });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Saved screens' }), 'Movers');
    expect(screen.getByRole('textbox', { name: 'Screen name' })).toHaveValue('Movers');
    expect(screen.getByRole('combobox', { name: 'Group 1 operator' })).toHaveValue('or');
    expect(screen.getByRole('table', { name: 'Screen results' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Save screen' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Replaced Movers.');
    });
    expect(sent.find((s) => s.path === 'Movers')?.body).toMatchObject({ revision: 2 });
    await pick(user, 'Delete “Movers”');
    expect(screen.getByRole('button', { name: 'Saved screen actions' })).toHaveFocus();
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Deleted Movers.');
    });
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    await waitFor(() => {
      expect(sent.at(-1)?.path).toBe('import');
    });
    expect(sent.at(-1)?.body).toEqual({
      screens: [{ name: 'Movers', filters: SAVED.filters, source: SAVED.source }],
    });
  });

  it('renames to the typed name, and has nothing to rename or delete on a new screen (FL1)', async () => {
    screens = [SAVED];
    const renamed = { ...SAVED, name: 'Runners', revision: 3 };
    routes({ '/api/screens/Movers/rename': { body: renamed } });
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findByRole('option', { name: 'Movers' });
    const actions = screen.getByRole('button', { name: 'Saved screen actions' });
    const items = async () => {
      await user.click(actions);
      return screen
        .getAllByRole('menuitem')
        .map((x) => [x.textContent, x.getAttribute('aria-disabled')]);
    };
    const name = screen.getByRole('textbox', { name: 'Screen name' });
    await user.type(name, 'Runners');
    expect(await items()).toEqual([
      ['Rename', 'true'],
      ['Delete', 'true'],
    ]);
    await user.keyboard('{Escape}');
    expect(actions).toHaveFocus();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Saved screens' }), 'Movers');
    expect(await items()).toEqual([
      ['Rename', 'true'],
      ['Delete “Movers”', 'false'],
    ]);
    await user.keyboard('{Escape}');
    await user.clear(name);
    await user.type(name, 'Runners');
    screens = [renamed];
    await pick(user, 'Rename to “Runners”');
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Renamed Movers to Runners.');
    });
    expect(screen.getByRole('combobox', { name: 'Saved screens' })).toHaveValue('Runners');
  });

  it('shows the symbols’ short names, sorted by them, and a line of the last closes (FL1)', async () => {
    setSymbolNames([
      { symbol: 'AAPL', display: 'ZZZ' },
      { symbol: 'BTC-USD', display: 'BTC' },
    ]);
    const [first, ...rest] = RESULT.rows;
    if (first === undefined) throw new Error('no row');
    // The others are as a result saved before FL1: no `spark`.
    screens = [
      { ...SAVED, result: { ...RESULT, rows: [{ ...first, spark: [1, 2, 3] }, ...rest] } },
    ];
    const user = userEvent.setup();
    const files = captureDownloads();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findByRole('option', { name: 'Movers' });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Saved screens' }), 'Movers');
    const table = screen.getByRole('table', { name: 'Screen results' });
    await user.click(within(table).getByRole('button', { name: 'Symbol' }));
    const shown = within(table).getAllByRole('rowheader');
    expect(shown.map((c) => c.textContent)).toEqual(['MSFT', 'NVDA', 'ZZZ']);
    expect(within(table).getByRole('button', { name: 'ZZZ' })).toHaveAttribute(
      'data-symbol-menu',
      'AAPL',
    );
    expect(shown.map((c) => c.nextElementSibling?.querySelectorAll('polyline').length)).toEqual([
      0, 0, 1,
    ]);
    const line = within(table).getByRole('columnheader', { name: 'Last 20 days' });
    expect(within(line).queryByRole('button')).toBeNull(); // no sort
    expect(screen.getByRole('list', { name: 'Left out' })).toHaveTextContent(/^BTC: too young/);
    await user.click(screen.getByRole('button', { name: 'Download CSV: screen results' }));
    files.restore();
    expect(await files.text(0)).toContain('\r\nAAPL,2026-11-20,23.56,0.77\r\n');
    expect(await files.text(0)).not.toMatch(/ZZZ|Last 20 days/);
  });

  it('says a taken name is taken on Rename, not that it changed meanwhile (LP11)', async () => {
    screens = [SAVED, { ...SAVED, name: 'Gappers', result: null }];
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findByRole('option', { name: 'Movers' });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Saved screens' }), 'Movers');
    const name = screen.getByRole('textbox', { name: 'Screen name' });
    await user.clear(name);
    await user.type(name, 'Gappers');
    await pick(user, 'Rename to “Gappers”');
    expect(await screen.findByText('A screen named “Gappers” already exists.')).toBeInTheDocument();
    expect(sent.some((s) => s.path.endsWith('/rename'))).toBe(false);
  });

  it('says a name taken in another window is taken, from the server’s 409 (LP11)', async () => {
    screens = [SAVED];
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findByRole('option', { name: 'Movers' });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Saved screens' }), 'Movers');
    const name = screen.getByRole('textbox', { name: 'Screen name' });
    await user.clear(name);
    await user.type(name, 'Gappers');
    await pick(user, 'Rename to “Gappers”');
    expect(await screen.findByText('A screen named “Gappers” already exists.')).toBeInTheDocument();
  });

  it('watches the loaded screen: Create watcher on its groups and symbols (NT2)', async () => {
    screens = [SAVED];
    const user = userEvent.setup();
    renderWithQuery(<ScreenerPage className={undefined} />);
    await screen.findByRole('option', { name: 'Movers' });
    await user.selectOptions(screen.getByRole('combobox', { name: 'Saved screens' }), 'Movers');
    await user.click(screen.getByRole('button', { name: 'Watch this screen' }));
    expect(useUiStore.getState()).toMatchObject({
      modal: 'watcher',
      watcherSeed: { title: 'Movers', filters: SAVED.filters, scope: { watchlist: 'Default' } },
    });
  });

  it('shows a saved screen opened from Ctrl+K with its name and last result (WV3)', async () => {
    screens = [SAVED];
    openScreen(SAVED); // before the page was ever drawn
    renderWithQuery(<ScreenerPage className={undefined} />);
    expect(screen.getByLabelText('Screen name')).toHaveValue('Movers');
    await waitFor(() => {
      expect(screen.getByLabelText('Saved screens')).toHaveValue('Movers');
    });
    expect(screen.getByRole('button', { name: /^MSFT/ })).toBeInTheDocument();
    // Rows from a chat proposal: neither the name nor the result is theirs.
    act(() => {
      useScreenerDraft.getState().load(fromFilters(SAVED.filters), SAVED.source);
    });
    expect(screen.getByLabelText('Screen name')).toHaveValue('');
    expect(screen.queryByRole('button', { name: /^MSFT/ })).not.toBeInTheDocument();
    act(() => {
      openScreen(SAVED); // while it is drawn
    });
    expect(screen.getByLabelText('Screen name')).toHaveValue('Movers');
    expect(screen.getByRole('button', { name: /^MSFT/ })).toBeInTheDocument();
  });
});
