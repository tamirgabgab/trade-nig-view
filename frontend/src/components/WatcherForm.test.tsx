import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Alert } from '../api/alerts.ts';
import type { MachineBody } from '../api/machine.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore, type WatcherSeed } from '../store/uiStore.ts';
import { PRICE_ALERT } from '../test/alertsBody.ts';
import { followedOf, MACHINE, machineOf } from '../test/machineBody.ts';
import {
  INDICATORS,
  jobRoutes,
  jsonResponse,
  MA_CROSS_SPEC,
  renderWithQuery,
  stubApi,
} from '../test/render.tsx';
import machines from './machineTemplates.json';
import { setSymbolNames } from './symbolName.ts';
import templates from './watcherTemplatesSaved.json';
import { WatcherDialog } from './WatcherDialog.tsx';

const FIELDS = {
  fields: [
    { id: 'price', label: 'Price', kind: 'price', description: '' },
    { id: 'change_pct', label: 'Change %', kind: 'pct', description: '' },
  ],
  sectors: [],
  regimes: [],
};

let posted: unknown[] = [];

beforeEach(() => {
  posted = [];
  useUiStore.setState({ ...useUiStore.getInitialState(), modal: 'watcher' });
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'AAPL' });
  stubApi({
    '/api/symbols': { body: [] },
    '/api/indicators': { body: INDICATORS },
    '/api/screens/fields': { body: FIELDS },
    '/api/alerts': (_url, init) => {
      posted.push(JSON.parse(init?.body as string));
      return jsonResponse({ ...PRICE_ALERT, note: null }, 201);
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Create watcher (NT2)', () => {
  it('creates a template’s watcher on a watchlist, re-arming after the settings’ bars', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher template' }),
      'golden_cross',
    );
    await user.selectOptions(
      await screen.findByRole('combobox', { name: 'Watcher symbols' }),
      'Default',
    );
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(useUiStore.getState().modal).toBeNull();
    });
    expect(posted).toEqual([
      {
        symbol: 'AAPL',
        title: 'Golden cross',
        trigger: 'rearm',
        active: true,
        rule: {
          kind: 'watcher',
          filters: templates.golden_cross,
          interval: '1D',
          adjusted: true,
          extended: false,
          scope: { watchlist: 'Default' },
          hold_bars: 1, // the server leaves it out: fires on the first true bar
          rearm_bars: 3,
          cooldown: 0,
        },
      },
    ]);
    expect(useUiStore.getState().toast?.message).toBe('Created watcher: Golden cross');
  });

  it('writes the name of the chart’s symbol, and watches its ticker (FL1)', async () => {
    setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
    useChartStore.setState({ symbol: '^GSPC' });
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    expect(screen.getByRole('option', { name: 'This symbol: SPX' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toEqual([expect.objectContaining({ symbol: '^GSPC' })]);
    });
  });

  it('offers no mark for a row: between two of them the row is never false (LK16)', async () => {
    stubApi({
      '/api/symbols': { body: [] },
      '/api/indicators': { body: [...INDICATORS, MA_CROSS_SPEC] },
      '/api/screens/fields': { body: FIELDS },
    });
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher template' }),
      'golden_cross',
    );
    const left = screen.getByRole('combobox', { name: 'Row 1.1: left' });
    await waitFor(() => {
      expect(within(left).getAllByRole('option', { name: /^MA Cross · / }).length).toBeGreaterThan(
        0,
      );
    });
    expect(within(left).queryByRole('option', { name: /Crosses/ })).toBeNull();
  });

  it('waits until the rule held so many bars in a row (LK7); a strategy has no such field', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    const held = screen.getByRole('spinbutton', { name: 'Held for (bars)' });
    await user.clear(held);
    await user.type(held, '5');
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({ rule: { hold_bars: 5 } });
    act(() => {
      useUiStore.setState({ modal: 'watcher' });
    });
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher rule kind' }),
      'strategy',
    );
    expect(screen.queryByRole('spinbutton', { name: 'Held for (bars)' })).toBeNull();
  });

  it('starts from the screen it was opened on (Watch this screen)', async () => {
    useUiStore.setState({
      modal: 'watcher',
      watcherSeed: {
        title: 'Movers',
        filters: templates.squeeze_release as WatcherSeed['filters'],
        scope: { universe: 'trading' },
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    expect(screen.getByRole('textbox', { name: 'Watcher name' })).toHaveValue('Movers');
    expect(screen.getByRole('combobox', { name: 'Watcher symbols' })).toHaveValue('\u0000trading');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Watcher trigger' }), 'every');
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      title: 'Movers',
      trigger: 'every',
      rule: { filters: templates.squeeze_release, scope: { universe: 'trading' } },
    });
  });

  it('edits a copy of a watcher: its whole rule, and the original paused (LK13)', async () => {
    const paused: unknown[] = [];
    stubApi({
      '/api/symbols': { body: [] },
      '/api/indicators': { body: INDICATORS },
      '/api/screens/fields': { body: FIELDS },
      '/api/expressions/check': { body: { ok: true, kind: 'bool' } },
      '/api/alerts': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...PRICE_ALERT, note: null }, 201);
      },
      '/api/alerts/w1': (_url, init) => {
        paused.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...PRICE_ALERT, note: null });
      },
    });
    const body = {
      symbol: 'MSFT',
      title: 'Dip',
      trigger: 'every' as const,
      active: true,
      telegram: true,
      paused_symbols: ['MSFT'], // on the Watch board (LK16)
      muted_symbols: ['NVDA'],
      rule: {
        kind: 'watcher' as const,
        filters: {
          indicators: [],
          groups: [
            {
              op: 'at_least' as const,
              k: 1,
              rows: [
                {
                  left: { expr: 'rsi(14)', ago: 0 },
                  op: 'lt' as const,
                  right: { value: 30, ago: 0 },
                  until: 35,
                },
                { left: { expr: 'close > open', ago: 0 } },
              ],
            },
          ],
        },
        interval: '1h' as const,
        adjusted: false,
        extended: false,
        scope: {},
        hold_bars: 4,
        rearm_bars: 7,
        cooldown: 9,
      },
    };
    const alert = { ...body, id: 'w1', kind: 'watcher', body } as unknown as Alert;
    useUiStore.setState({ modal: 'watcher', watcherSeed: alert });
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    expect(screen.getByRole('dialog', { name: 'Edit a copy of a watcher' })).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Watcher name' })).toHaveValue('Dip (copy)');
    expect(screen.getByRole('checkbox', { name: /^Pause Dip/ })).toBeChecked();
    // A paused or muted row is of the same symbols only, and is said (LK16).
    const rows = 'On the Watch board, as in the original: paused MSFT; muted NVDA.';
    const watched = screen.getByRole('combobox', { name: 'Watcher symbols' });
    await user.selectOptions(watched, 'The trading universe');
    expect(screen.queryByText(rows)).toBeNull();
    await user.selectOptions(watched, 'This symbol: MSFT');
    expect(screen.getByText(rows)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(paused).toEqual([{ active: false }]);
    });
    expect(posted).toEqual([{ ...body, title: 'Dip (copy)' }]);
  });

  it('offers extended hours on 1m to 30m bars only', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    const bars = screen.getByRole('combobox', { name: 'Watcher interval' });
    expect(screen.queryByRole('checkbox', { name: 'Extended hours' })).toBeNull();
    await user.selectOptions(bars, '5m');
    expect(screen.getByRole('checkbox', { name: 'Extended hours' })).toBeInTheDocument();
    await user.selectOptions(bars, '1h');
    expect(screen.queryByRole('checkbox', { name: 'Extended hours' })).toBeNull();
  });

  it('watches the research universe on daily bars only, once a night', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    const bars = screen.getByRole('combobox', { name: 'Watcher interval' });
    await user.selectOptions(bars, '1h');
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher symbols' }),
      '\u0000research',
    );
    expect(bars).toHaveValue('1D');
    expect(bars).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({ rule: { interval: '1D', scope: { universe: 'research' } } });
  });
});

describe('Expressions and strategies in a watcher (NT3)', () => {
  const checks: string[] = [];
  beforeEach(() => {
    checks.length = 0;
    stubApi({
      '/api/symbols': { body: [] },
      '/api/indicators': { body: INDICATORS },
      '/api/screens/fields': { body: FIELDS },
      '/api/expressions/check': (_url, init) => {
        const { text } = JSON.parse(init?.body as string) as { text: string };
        checks.push(text);
        const full = text.replace('$trend', 'sma(20) > sma(50)');
        return jsonResponse({ ok: true, text: full, kind: 'bool', lookback: 50, price: false });
      },
      '/api/strategies': {
        body: {
          saved: [],
          examples: [],
          python: [
            {
              module: 'trend',
              description: 'Above its SMA',
              error: null,
              builtin: false,
              params: [
                { name: 'length', type: 'int', default: 20, label: 'Length', min: 2, max: 50 },
              ],
            },
            { module: 'broken', description: '', error: 'line 1', builtin: false, params: [] },
          ],
        },
      },
      '/api/alerts': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...PRICE_ALERT, note: null }, 201);
      },
    });
  });

  it('makes a row one true/false expression, its saved name written out when it is created', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1.1: left' }), 'expr');
    expect(screen.getByRole('combobox', { name: 'Row 1.1: operator' })).toHaveValue('is_true');
    await user.type(screen.getByRole('textbox', { name: 'Row 1.1: left expression' }), '$trend');
    expect(await screen.findByText('True or false, from 50 bars')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      rule: {
        filters: {
          indicators: [],
          groups: [{ op: 'and', rows: [{ left: { expr: 'sma(20) > sma(50)' } }] }],
        },
      },
    });
    expect(checks).toContain('$trend');
  });

  it('compares a numeric expression as a side of a row', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1.1: left' }), 'expr');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1.1: operator' }), 'gt');
    await user.type(screen.getByRole('textbox', { name: 'Row 1.1: left expression' }), 'rsi(14)');
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      rule: {
        filters: {
          groups: [{ rows: [{ left: { expr: 'rsi(14)' }, op: 'gt', right: { value: 0 } }] }],
        },
      },
    });
  });

  it('watches a Python strategy’s entries, offering only files that load', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher rule kind' }),
      'strategy',
    );
    const file = screen.getByRole('combobox', { name: 'Watcher strategy' });
    expect(await screen.findByRole('option', { name: 'trend.py' })).toBeInTheDocument();
    expect(screen.queryByRole('option', { name: 'broken.py' })).toBeNull();
    await user.selectOptions(file, 'trend');
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher strategy side' }),
      'both',
    );
    expect(screen.queryByRole('combobox', { name: 'Watcher template' })).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      title: 'trend',
      rule: {
        filters: { indicators: [], groups: [] },
        strategy: { name: 'trend', side: 'both', params: {} },
      },
    });
  });
});

describe('Create watcher’s follow-up (NT4)', () => {
  it('follows Settings’ plan unless given its own, with an exit condition, or none', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher template' }),
      'golden_cross',
    );
    const follow = screen.getByRole('combobox', { name: 'Follow-up' });
    expect(follow).toHaveValue('default');
    await user.selectOptions(follow, 'own');
    await user.selectOptions(screen.getByLabelText('Follow-up exit condition'), 'expression');
    await user.type(screen.getByLabelText('Follow-up exit expression'), 'close < sma(20)');
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      follow_up: { on: true, exit: 'expression', exit_expr: 'close < sma(20)' },
    });
  });

  it('off says so: the watcher keeps no shadow trades', async () => {
    const user = userEvent.setup();
    renderWithQuery(<WatcherDialog />);
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher template' }),
      'golden_cross',
    );
    await user.selectOptions(screen.getByRole('combobox', { name: 'Follow-up' }), 'off');
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({ follow_up: { on: false } });
  });
});

describe('a watcher’s state machine (LK14)', () => {
  const create = async (user: ReturnType<typeof userEvent.setup>) => {
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
  };
  const checks: unknown[] = [];
  const asked: MachineBody[] = [];
  /** What the server says of the machine that is written: its counts, unless it refuses it. */
  let refused: string | null = null;
  const open = async (user: ReturnType<typeof userEvent.setup>, copied: Alert | null = null) => {
    checks.length = 0;
    asked.length = 0;
    refused = null;
    useUiStore.setState({ modal: 'watcher', watcherSeed: copied });
    stubApi({
      '/api/symbols': { body: [] },
      '/api/indicators': { body: INDICATORS },
      '/api/screens/fields': { body: FIELDS },
      '/api/expressions/check': (_url, init) => {
        checks.push(JSON.parse(init?.body as string));
        return jsonResponse({ ok: true, text: '', kind: 'bool', lookback: 1, price: false });
      },
      '/api/machine': (_url, init) => {
        asked.push(JSON.parse(init?.body as string) as MachineBody);
        return refused === null
          ? jsonResponse(machineOf(['2026-12-18']))
          : jsonResponse({ title: 'Refused', status: 422, detail: refused }, 422);
      },
      ...jobRoutes('/api/machine/followed', '/api/machine/followed/jobs', followedOf()),
      '/api/alerts': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return refused === null
          ? jsonResponse({ ...PRICE_ALERT, note: null }, 201)
          : jsonResponse({ title: 'Refused', status: 422, detail: refused }, 422);
      },
    });
    renderWithQuery(<WatcherDialog />);
    if (copied === null)
      await user.selectOptions(
        screen.getByRole('combobox', { name: 'Watcher rule kind' }),
        'machine',
      );
  };
  const template = (user: ReturnType<typeof userEvent.setup>, id: string) =>
    user.selectOptions(screen.getByRole('combobox', { name: 'Watcher template' }), id);
  const box = (name: string) => screen.getByRole('textbox', { name });
  const drawing = () => screen.getByRole('group', { name: 'State machine' });
  /** A line of the drawing. */
  const part = (id: string) => {
    const line = drawing().querySelector<HTMLElement>(`[data-part="${id}"]`);
    if (line === null) throw new Error(`no line ${id}`);
    return line;
  };
  /** Pull the arrow of a line from its end to a state's box, and let go. */
  const pull = (from: string, to: string) => {
    const handle = part(from).parentElement?.querySelector<HTMLElement>(
      'span[aria-hidden]:last-child',
    );
    if (handle == null) throw new Error(`${from} has no handle`);
    handle.setPointerCapture = () => undefined;
    document.elementFromPoint = () => drawing().querySelector(`[data-state="${to}"]`);
    fireEvent.pointerDown(handle, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(handle, { clientX: 60, clientY: 90 });
    fireEvent.pointerUp(handle);
  };

  it('creates a template’s machine: it fires on every entering, with no hold and no cooldown', async () => {
    const user = userEvent.setup();
    await open(user);
    expect(screen.queryByRole('combobox', { name: 'Watcher trigger' })).not.toBeInTheDocument();
    expect(screen.queryByRole('spinbutton', { name: 'Cooldown (bars)' })).not.toBeInTheDocument();
    await template(user, 'breakout_pullback');
    // The start reads nothing remembered.
    await waitFor(() => {
      expect(checks).toContainEqual({
        text: 'close > lag(highest(high, 20), 1)',
        interval: '1D',
        remembered: [],
      });
    });
    await user.click(part('1 0'));
    await waitFor(() => {
      expect(checks).toContainEqual({
        text: 'low <= @level',
        interval: '1D',
        remembered: expect.arrayContaining(['entry_low', 'level', 'top']) as unknown,
      });
    });
    await create(user);
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      title: 'Breakout, pullback, continuation',
      trigger: 'every',
      rule: {
        filters: { groups: [] },
        machine: machines[0]?.machine,
        hold_bars: 1,
        cooldown: 0,
      },
    });
  });

  it('opens a copy of a machine as it is', async () => {
    const user = userEvent.setup();
    const machine = machines[1]?.machine;
    const rule = { kind: 'watcher', filters: { groups: [] }, interval: '4h', machine };
    const copied = { ...PRICE_ALERT, id: 'w1', title: 'Squeeze', body: { rule } };
    await open(user, copied as unknown as Alert);
    expect(screen.getByRole('combobox', { name: 'Watcher rule kind' })).toHaveValue('machine');
    expect(part('2')).toHaveTextContent('Release');
    await user.click(screen.getByRole('checkbox', { name: /^Pause Squeeze/ }));
    await create(user);
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      title: 'Squeeze (copy)',
      rule: { interval: '4h', machine: machines[1]?.machine },
    });
  });

  it('marks a row of Idle, and the state whose picked row is removed (LK16)', async () => {
    const user = userEvent.setup();
    const rule = { kind: 'watcher', filters: { groups: [] }, machine: machines[1]?.machine };
    const copied = { ...PRICE_ALERT, trigger: 'every', body: { rule } };
    await open(user, copied as unknown as Alert);
    await user.click(part('0 0'));
    expect(part('0 0')).toHaveAttribute('aria-pressed', 'true');
    await user.click(part('2 1'));
    expect(part('2 1')).toHaveAttribute('aria-pressed', 'true');
    await user.click(screen.getByRole('button', { name: 'Remove State 2 row 2' }));
    expect(part('2')).toHaveAttribute('aria-pressed', 'true');
    // Rows written in its place re-arm, as a new watcher's do: a machine's own is always `every`.
    await user.selectOptions(screen.getByRole('combobox', { name: 'Watcher rule kind' }), 'rows');
    expect(screen.getByRole('combobox', { name: 'Watcher trigger' })).toHaveValue('rearm');
  });

  it('is built by hand: a second state, a row to it, a value it remembers', async () => {
    const user = userEvent.setup();
    await open(user);
    await create(user);
    expect(await screen.findByRole('alert')).toHaveTextContent('Idle, row 1 is empty');
    await user.type(box('Idle row 1 condition'), 'close > open');
    await user.click(screen.getByRole('button', { name: 'Add a state' }));
    expect(box('State 2 name')).toHaveFocus();
    await user.clear(box('State 2 name'));
    await user.type(box('State 2 name'), 'Hold');
    await user.click(screen.getByRole('button', { name: 'Remember a value in State 2' }));
    await user.type(box('State 2 remembered value 1 name'), 'stop');
    await user.type(box('State 2 remembered value 1 expression'), '@low_since');
    await user.click(screen.getByRole('checkbox', { name: 'State 2 rings on entering' }));
    // Only the fields of what is picked in the drawing are there.
    expect(screen.queryByRole('textbox', { name: 'State 1 name' })).toBeNull();
    await user.click(part('1'));
    await user.click(screen.getByRole('button', { name: 'Add row to State 1' }));
    await user.type(box('State 1 row 1 condition'), 'close > @entry_high');
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'State 1 row 1 goes to' }),
      'Hold',
    );
    await user.click(part('cancel when'));
    expect(box('Cancel condition')).toHaveFocus();
    await user.type(box('Cancel condition'), 'close < @entry_low');
    await create(user);
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      rule: {
        machine: {
          start: [{ when: 'close > open', to: 'State 1' }],
          states: [
            {
              name: 'State 1',
              moves: [{ when: 'close > @entry_high', to: 'Hold' }],
              limit: 20,
              after: 'Idle',
              ring: true,
              remember: [],
            },
            {
              name: 'Hold',
              moves: [],
              limit: 20,
              after: 'Idle',
              ring: true,
              remember: [{ name: 'stop', expr: '@low_since' }],
            },
          ],
          cancel: 'close < @entry_low',
        },
      },
    });
  });

  it('is wired in its drawing: an arrow pulled to another state, and a row that is new (LK15)', async () => {
    const user = userEvent.setup();
    await open(user);
    await template(user, 'breakout_pullback');
    // To its own state it starts again; Idle is not left for Idle, nor a limit's own state.
    pull('1 0', '1');
    expect(screen.getByRole('combobox', { name: 'State 1 row 1 goes to' })).toHaveValue('1');
    pull('1 limit', '1');
    pull('1 limit', '3');
    expect(screen.getByRole('combobox', { name: 'State 1 time limit goes to' })).toHaveValue('3');
    pull('0 0', '0');
    pull('2 add', '1');
    expect(box('State 2 row 2 condition')).toHaveFocus();
    expect(screen.getByRole('combobox', { name: 'State 2 row 2 goes to' })).toHaveValue('1');
    await user.type(box('State 2 row 2 condition'), 'close < open');
    await user.click(part('0 add')); // a click: to the first state
    expect(box('Idle row 2 condition')).toHaveFocus();
    await user.type(box('Idle row 2 condition'), 'high > 9');
    await create(user);
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      rule: {
        machine: {
          start: [{ to: 'Breakout' }, { when: 'high > 9', to: 'Breakout' }],
          states: [
            { moves: [{ when: 'low <= @level', to: 'Breakout' }], after: 'Continuation' },
            { moves: [{ to: 'Continuation' }, { when: 'close < open', to: 'Breakout' }] },
            {},
          ],
        },
      },
    });
  });

  it('counts the machine that is written, a moment after a change, or says why it cannot (LK15)', async () => {
    const user = userEvent.setup();
    await open(user);
    expect(await screen.findByText('No counts yet. Idle, row 1 is empty')).toBeInTheDocument();
    await template(user, 'breakout_pullback');
    await waitFor(() => {
      expect(part('1 0')).toHaveTextContent('145');
    });
    expect(asked).toEqual([
      expect.objectContaining({
        symbol: 'AAPL',
        of: { kind: 'draft', rule: expect.objectContaining({ machine: MACHINE }) as unknown },
        replay: null,
      }),
    ]);
    await user.click(part('1 0'));
    expect(screen.getByText(/145 of the 161 times it left Breakout/)).toBeInTheDocument();

    // While it changes, the numbers are of the machine as it was; what it refuses has none.
    refused = 'Continuation: nothing goes to it';
    pull('2 0', '0');
    expect(drawing()).toHaveAttribute('aria-busy', 'true');
    expect(part('1 0')).toHaveTextContent('145');
    expect(await screen.findByText(`No counts yet. ${refused}`)).toBeInTheDocument();
    expect(part('1 0')).toHaveTextContent(/^1low <= @level$/);

    // Sent as it is, the state the refusal names is picked.
    await create(user);
    expect(await screen.findByRole('alert')).toHaveTextContent(refused);
    expect(box('State 3 name')).toHaveValue('Continuation');
    await user.click(screen.getByRole('button', { name: 'Remove state 3' }));
    expect(screen.getByRole('group', { name: 'Idle' })).toBeInTheDocument();
  });

  it('keeps the side to measure while the machine changes, and says its answer is not this one’s (LK15)', async () => {
    const user = userEvent.setup();
    await open(user);
    await template(user, 'breakout_pullback');
    await user.click(screen.getByText(/^How often each state was reached/));
    const measure = screen.getByRole('button', { name: 'Measure what followed' });
    await waitFor(() => {
      expect(measure).toBeEnabled();
    });
    const side = screen.getByRole('combobox', { name: 'Side' });
    await user.selectOptions(side, 'Short');
    await user.click(measure);
    const answer = { name: 'What followed each state on AAPL' };
    expect(await screen.findByRole('table', answer)).toBeInTheDocument();
    pull('2 add', '1'); // a row with no condition: the machine is not whole
    expect(measure).toBeDisabled();
    expect(screen.queryByRole('table', answer)).toBeNull();
    await user.type(box('State 2 row 2 condition'), 'close < open');
    expect(await screen.findByText(/^What was measured last is of another/)).toBeInTheDocument();
    expect(side).toHaveValue('short');
  });

  it('counts up to the bar of a replay, on its symbol alone (LK15)', async () => {
    const user = userEvent.setup();
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2026-12-14' });
    await open(user);
    await template(user, 'breakout_pullback');
    await waitFor(() => {
      expect(asked[0]?.replay).toEqual({ time: Date.UTC(2026, 11, 14) / 1000, interval: '1D' });
    });
    act(() => {
      useReplayStore.setState({ symbol: 'MSFT' });
    });
    await waitFor(() => {
      expect(asked[1]?.replay).toBeNull();
    });
    useReplayStore.setState(useReplayStore.getInitialState());
  });
});
