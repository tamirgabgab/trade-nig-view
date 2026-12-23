import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Alert } from '../api/alerts.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore, type WatcherSeed } from '../store/uiStore.ts';
import { PRICE_ALERT } from '../test/alertsBody.ts';
import { INDICATORS, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import machines from './machineTemplates.json';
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
  const asked: unknown[] = [];
  const open = async (user: ReturnType<typeof userEvent.setup>, copied: Alert | null = null) => {
    asked.length = 0;
    useUiStore.setState({ modal: 'watcher', watcherSeed: copied });
    stubApi({
      '/api/symbols': { body: [] },
      '/api/indicators': { body: INDICATORS },
      '/api/screens/fields': { body: FIELDS },
      '/api/expressions/check': (_url, init) => {
        asked.push(JSON.parse(init?.body as string));
        return jsonResponse({ ok: true, text: '', kind: 'bool', lookback: 1, price: false });
      },
      '/api/alerts': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...PRICE_ALERT, note: null }, 201);
      },
    });
    renderWithQuery(<WatcherDialog />);
    if (copied === null)
      await user.selectOptions(
        screen.getByRole('combobox', { name: 'Watcher rule kind' }),
        'machine',
      );
  };

  it('creates a template’s machine: it fires on every entering, with no hold and no cooldown', async () => {
    const user = userEvent.setup();
    await open(user);
    expect(screen.queryByRole('combobox', { name: 'Watcher trigger' })).not.toBeInTheDocument();
    expect(screen.queryByRole('spinbutton', { name: 'Cooldown (bars)' })).not.toBeInTheDocument();
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Watcher template' }),
      'breakout_pullback',
    );
    await waitFor(() => {
      expect(asked).toContainEqual({
        text: 'low <= @level',
        interval: '1D',
        remembered: expect.arrayContaining(['entry_low', 'level', 'top']) as unknown,
      });
    });
    // The start reads nothing remembered.
    await waitFor(() => {
      expect(asked).toContainEqual({
        text: 'close > lag(highest(high, 20), 1)',
        interval: '1D',
        remembered: [],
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
    expect(screen.getByRole('textbox', { name: 'State 2 name' })).toHaveValue('Release');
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

  it('is built by hand: a second state, a row to it, a value it remembers', async () => {
    const user = userEvent.setup();
    await open(user);
    const box = (name: string) => screen.getByRole('textbox', { name });
    await create(user);
    expect(await screen.findByRole('alert')).toHaveTextContent('Idle: row 1 is empty');
    await user.type(box('Idle row 1 condition'), 'close > open');
    await user.click(screen.getByRole('button', { name: 'Add a state' }));
    await user.clear(box('State 2 name'));
    await user.type(box('State 2 name'), 'Hold');
    await user.click(screen.getByRole('button', { name: 'Add a row to State 1' }));
    await user.type(box('State 1 row 1 condition'), 'close > @entry_high');
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'State 1 row 1 goes to' }),
      'Hold',
    );
    await user.click(screen.getByRole('button', { name: 'Remember a value in State 2' }));
    await user.type(box('State 2 remembered value 1 name'), 'stop');
    await user.type(box('State 2 remembered value 1 expression'), '@low_since');
    await user.click(screen.getByRole('checkbox', { name: 'State 2 rings on entering' }));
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
});
