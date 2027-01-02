/// <reference types="node" />
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { appDefaults, resetSettingsSync } from '../store/settingsSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { LOSS_MODES } from '../store/taxSettings.ts';
import { useThemeStore } from '../store/themeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { useLaneLooks } from '../store/laneLooks.ts';
import { INDICATORS, jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { PendingAsk } from './PendingAsk.tsx';
import { SettingsDialog } from './SettingsDialog.tsx';
import { SECTIONS } from './settingsIndex.ts';

const RISK = { position: 5000, side: 'short', level: 0.95 } as const;

beforeEach(() => {
  localStorage.clear();
  resetSettingsSync();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useThemeStore.setState(useThemeStore.getInitialState());
  useMyDefaults.setState(useMyDefaults.getInitialState());
  useDrawingStore.setState(useDrawingStore.getInitialState());
  useIndicatorPicks.setState(useIndicatorPicks.getInitialState());
  useUiStore.setState({ modal: 'settings', settingsSection: null, toast: null, ask: null });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const SAVED_TEMPLATE = {
  name: 'Swing setup',
  revision: 1,
  problems: [],
  items: [
    {
      id: 'ema',
      version: 1,
      params: { length: 50, source: 'close', offset: 0 },
      styles: { ma: { color: '#ff0000', line_width: 3, line_style: 'dashed', visible: true } },
      visible: true,
      pane_stretch: null,
    },
  ],
};

describe('SettingsDialog (DEF0)', () => {
  it('lists the sections down the side, ↓ moves between them', async () => {
    renderWithQuery(<SettingsDialog />);
    const list = screen.getByRole('tablist', { name: 'Settings sections' });
    expect(list).toHaveAttribute('aria-orientation', 'vertical');
    const general = screen.getByRole('tab', { name: 'General' });
    expect(general).toHaveAttribute('aria-selected', 'true');
    general.focus();
    await userEvent.keyboard('{ArrowDown}{ArrowDown}');
    expect(screen.getByRole('tab', { name: 'Chart' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('checkbox', { name: /Volume/ })).toBeInTheDocument();
  });

  it('search finds a setting and opens its section', async () => {
    renderWithQuery(<SettingsDialog />);
    await userEvent.type(screen.getByRole('searchbox', { name: 'Search settings' }), 'zone');
    await userEvent.click(screen.getByRole('button', { name: 'Time zone · Dates & time' }));
    expect(screen.getByRole('tab', { name: 'Dates & time' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(screen.getByLabelText('Time zone')).toBeInTheDocument();
    expect(screen.getByRole('searchbox')).toHaveValue('');
    await userEvent.type(screen.getByRole('searchbox'), 'qwerty');
    expect(screen.getByText('No setting matches “qwerty”.')).toBeInTheDocument();
  });

  it('search finds the Day trading tab’s own groups too (DEF11)', async () => {
    renderWithQuery(<SettingsDialog />);
    const box = screen.getByRole('searchbox', { name: 'Search settings' });
    await userEvent.type(box, 'flat');
    expect(screen.getByRole('button', { name: 'Flat by · Day trading' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Flat-by alert · Day trading' })).toBeVisible();
    await userEvent.clear(box);
    await userEvent.type(box, 'block');
    expect(
      screen.getByRole('button', { name: 'No “entered” on a BLOCK · Day trading' }),
    ).toBeVisible();
    await userEvent.clear(box);
    await userEvent.type(box, "range's");
    expect(screen.getByRole('button', { name: "Range's tolerance · Day trading" })).toBeVisible();
    await userEvent.clear(box);
    await userEvent.type(box, "day's risk");
    expect(
      screen.getByRole('button', { name: 'Day’s risk at the stops · Day trading' }),
    ).toBeVisible();
  });

  it('Market data and Storage: search finds them, Reset section puts them back (DEF5)', async () => {
    stubApi({});
    renderWithQuery(<SettingsDialog />);
    await userEvent.type(screen.getByRole('searchbox', { name: 'Search settings' }), 'dollar');
    await userEvent.click(screen.getByRole('button', { name: 'Dollar rate source · Market data' }));
    fireEvent.change(await screen.findByLabelText('Dollar rate source'), {
      target: { value: 'yahoo' },
    });
    expect(useSettingsStore.getState().marketData.fx_source).toBe('yahoo');
    fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
    expect(useSettingsStore.getState().marketData.fx_source).toBe('boi');
    fireEvent.click(screen.getByRole('tab', { name: 'Storage' }));
    expect(await screen.findByRole('button', { name: 'Clear the bars cache' })).toBeVisible();
  });

  it('Reset section and Reset all put the app’s defaults back, with Undo; my defaults stay', () => {
    useThemeStore.getState().setTheme('paper');
    useSettingsStore.getState().set({ volume: false });
    useMyDefaults.getState().save('risk', RISK);
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('tab', { name: 'Appearance' }));
    fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
    expect(useThemeStore.getState().theme).toBe('dark');
    expect(useSettingsStore.getState().volume).toBe(false); // Chart: another section
    const { privacy } = useSettingsStore.getState();
    useSettingsStore.getState().set({ privacy: { ...privacy, hide_amounts: true } });
    useUiStore.getState().toast?.action?.run();
    expect(useThemeStore.getState().theme).toBe('paper');
    expect(useSettingsStore.getState().privacy.hide_amounts).toBe(true); // QW7: hidden since

    fireEvent.click(screen.getByRole('button', { name: 'Reset all' }));
    expect(useSettingsStore.getState().privacy.hide_amounts).toBe(true); // QW5: still hidden
    expect(useThemeStore.getState().theme).toBe('dark');
    expect(useSettingsStore.getState().volume).toBe(true);
    expect(useMyDefaults.getState().risk).toEqual(RISK);
  });

  it('Tax resets its own choices only; Planner and Portfolio leave them (RM0)', () => {
    const { planner, portfolio, set } = useSettingsStore.getState();
    const mine = { gains_tax_pct: 30, losses: LOSS_MODES.lenient };
    const tax = {
      tax_base: 'nominal',
      incomes_ils: { 2026: 300_000 },
      bought_back: 'exclude',
      bought_back_days: 30,
      min_saving_ils: 500,
      advance_losses: 'strict',
      advance_remind_days: 10,
    } as const;
    set({
      planner: { ...planner, ...mine, worlds: 700 },
      portfolio: { ...portfolio, ...tax, min_trade_ils: 5_000 },
    });
    renderWithQuery(<SettingsDialog />);
    const reset = (tab: string) => {
      fireEvent.click(screen.getByRole('tab', { name: tab }));
      fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
      return useSettingsStore.getState();
    };
    expect(reset('Planner').planner).toEqual({ ...planner, ...mine });
    expect(reset('Portfolio').portfolio).toEqual({ ...portfolio, ...tax });
    set({ planner: { ...planner, ...mine, worlds: 700 } });
    const after = reset('Tax');
    expect(after.planner).toEqual({ ...planner, worlds: 700 });
    expect(after.portfolio).toEqual(portfolio);
  });

  it('under Ask before: Always, a reset asks first; Cancel keeps the settings (DEF3)', () => {
    useThemeStore.getState().setTheme('paper');
    const general = useSettingsStore.getState().general;
    useSettingsStore.getState().set({ general: { ...general, confirm: 'always' } });
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('button', { name: 'Reset all' }));
    expect(useThemeStore.getState().theme).toBe('paper');
    const ask = useUiStore.getState().ask;
    expect(ask?.confirmLabel).toBe('Reset all');
    act(() => {
      ask?.run();
    });
    expect(useThemeStore.getState().theme).toBe('dark');
    expect(useSettingsStore.getState().general.confirm).toBe('bulk');
  });

  it('stands the sections under headings that no tab name and no arrow key meets (FL1)', async () => {
    renderWithQuery(<SettingsDialog />);
    for (const name of ['Display', 'Data & analysis', 'Money', 'Automation', 'Defaults & app']) {
      expect(screen.getByText(name)).toHaveAttribute('aria-hidden', 'true');
    }
    const tabs = screen.getAllByRole('tab');
    expect(tabs).toHaveLength(SECTIONS.length);
    for (const [i, [, name]] of SECTIONS.entries()) expect(tabs[i]).toHaveAccessibleName(name);
    screen.getByRole('tab', { name: 'General' }).focus();
    await userEvent.keyboard('{ArrowDown}');
    expect(screen.getByRole('tab', { name: 'Appearance' })).toHaveFocus();
  });

  it('marks a section with a changed setting and counts them beside Reset section (FL1)', () => {
    renderWithQuery(<SettingsDialog />);
    const marked = () =>
      screen
        .getAllByRole('tab')
        .filter((tab) => tab.querySelector('[aria-hidden="true"]') !== null)
        .map((tab) => tab.textContent);
    expect(marked()).toEqual([]);
    const { planner, set } = useSettingsStore.getState();
    act(() => {
      useThemeStore.getState().setTheme('paper');
      set({ planner: { ...planner, gains_tax_pct: 30 } }); // the Planner's part, shown on Tax
      useMyDefaults.getState().save('risk', RISK);
      useDrawingStore.setState({ magnet: 'weak' });
    });
    expect(marked()).toEqual(['Appearance', 'Tax', 'Indicators & drawings']);
    fireEvent.click(screen.getByRole('tab', { name: 'Appearance' }));
    expect(screen.getByText('1 setting here differs from the app’s defaults.')).toBeVisible();
    act(() => {
      set({ density: 'comfortable' });
    });
    expect(screen.getByText('2 settings here differ from the app’s defaults.')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
    expect(screen.queryByText(/here differ/)).toBeNull();
    act(() => {
      useDrawingStore.setState({ magnet: 'off' });
    });
    expect(marked()).toEqual(['Tax']);
  });

  it('Changed only lists what differs, narrowed by the search, until a section is opened (FL1)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<SettingsDialog />);
    const box = () => screen.getByRole('checkbox', { name: 'Changed only' });
    const rows = () =>
      within(screen.getByRole('list', { name: 'Changed settings' }))
        .getAllByRole('listitem')
        .map((row) => row.textContent);
    await user.click(box());
    expect(screen.getByText('Every setting is at the app’s default.')).toBeVisible();
    const { planner, chart, set } = useSettingsStore.getState();
    act(() => {
      set({
        planner: { ...planner, gains_tax_pct: 30, worlds: 700 },
        chart: { ...chart, smallChart: null },
        textScale: 1.1,
      });
    });
    expect(rows()).toEqual([
      'Text size · AppearanceReset',
      'Small chart · ChartReset',
      'Worlds · PlannerReset',
      'Gains tax · TaxReset',
    ]);
    expect(screen.getByText('4 settings differ from the app’s defaults.')).toBeVisible();
    await user.type(screen.getByRole('searchbox'), 'tax');
    expect(rows()).toEqual(['Gains tax · TaxReset']);
    await user.type(screen.getByRole('searchbox'), 'es');
    expect(screen.getByText('No changed setting matches “taxes”.')).toBeVisible();

    await user.clear(screen.getByRole('searchbox'));
    await user.click(screen.getByRole('button', { name: 'Gains tax · Tax' }));
    expect(box()).not.toBeChecked();
    expect(screen.getByRole('tab', { name: 'Tax' })).toHaveAttribute('aria-selected', 'true');
    await user.click(box());
    await user.click(screen.getByRole('tab', { name: 'Chart' }));
    expect(box()).not.toBeChecked();
    expect(screen.getByLabelText('Grid lines')).toBeVisible();
  });

  it('opens on a section, not on the last search or filter; a link to a section clears them (FL1)', async () => {
    const user = userEvent.setup();
    renderWithQuery(<SettingsDialog />);
    const filter = async () => {
      await user.type(screen.getByRole('searchbox'), 'zone');
      await user.click(screen.getByRole('checkbox', { name: 'Changed only' }));
    };
    const cleared = () => {
      expect(screen.getByRole('searchbox')).toHaveValue('');
      expect(screen.getByRole('checkbox', { name: 'Changed only' })).not.toBeChecked();
    };
    await filter();
    act(() => {
      useUiStore.getState().closeModal('settings');
    });
    act(() => {
      useUiStore.getState().openModal('settings');
    });
    cleared();
    expect(screen.getByLabelText('Start-up view')).toBeVisible();
    await filter();
    act(() => {
      useUiStore.getState().openSettingsSection('dates');
    });
    cleared();
    expect(screen.getByLabelText('Date format')).toBeVisible();
  });

  it('Reset puts one setting back with Undo, and the focus on the next row’s (FL1)', async () => {
    const user = userEvent.setup();
    const { set } = useSettingsStore.getState();
    set({ textScale: 1.1, density: 'comfortable', volume: false });
    renderWithQuery(<SettingsDialog />);
    await user.click(screen.getByRole('checkbox', { name: 'Changed only' }));
    await user.click(screen.getByRole('button', { name: 'Reset Text size' }));
    expect(useSettingsStore.getState()).toMatchObject({
      textScale: 1,
      density: 'comfortable',
      volume: false,
    });
    expect(screen.queryByRole('button', { name: 'Text size · Appearance' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Reset Density' })).toHaveFocus();
    expect(useUiStore.getState().toast?.message).toBe('Text size is back to the app’s default.');
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useSettingsStore.getState().textScale).toBe(1.1);
    await user.click(screen.getByRole('button', { name: 'Reset Volume' })); // the last row
    expect(screen.getByRole('button', { name: 'Reset Density' })).toHaveFocus();
    await user.click(screen.getByRole('button', { name: 'Reset Density' }));
    await user.click(screen.getByRole('button', { name: 'Reset Text size' }));
    expect(screen.getByRole('checkbox', { name: 'Changed only' })).toHaveFocus();
    expect(screen.getByText('Every setting is at the app’s default.')).toBeVisible();
  });

  it('a search result that differs has its own Reset too (FL1)', async () => {
    useSettingsStore.getState().set({ lastPriceLine: false });
    renderWithQuery(<SettingsDialog />);
    await userEvent.type(screen.getByRole('searchbox'), 'line');
    const resets = screen.getAllByRole('button', { name: /^Reset .*line/i });
    expect(resets.map((b) => b.getAttribute('aria-label'))).toEqual(['Reset Last price line']);
    await userEvent.click(screen.getByRole('button', { name: 'Reset Last price line' }));
    expect(useSettingsStore.getState().lastPriceLine).toBe(true);
    expect(screen.getByRole('button', { name: 'Last price line · Chart' })).toBeVisible();
  });

  it('under Ask before: Always, one setting’s Reset asks first (FL1)', async () => {
    const user = userEvent.setup();
    const { general, set } = useSettingsStore.getState();
    set({ general: { ...general, confirm: 'always' }, volume: false });
    renderWithQuery(
      <>
        <SettingsDialog />
        <PendingAsk />
      </>,
    );
    await user.click(screen.getByRole('checkbox', { name: 'Changed only' }));
    const reset = () => screen.getByRole('button', { name: 'Reset Volume' });
    await user.click(reset());
    const ask = () => screen.getByRole('alertdialog', { name: 'Reset Volume?' });
    await user.click(within(ask()).getByRole('button', { name: 'Cancel' }));
    expect(useSettingsStore.getState().volume).toBe(false);
    await user.click(reset());
    await user.click(within(ask()).getByRole('button', { name: 'Reset' }));
    expect(useSettingsStore.getState().volume).toBe(true);
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(screen.getByRole('button', { name: 'Reset Ask before' })).toHaveFocus();
  });

  it('General sets where the app opens, the start-up chart, messages, sounds and notifications', () => {
    renderWithQuery(<SettingsDialog />);
    const general = () => useSettingsStore.getState().general;
    fireEvent.change(screen.getByLabelText('Start-up view'), { target: { value: 'planner' } });
    fireEvent.change(screen.getByLabelText('Planner opens on'), { target: { value: 'last' } });
    fireEvent.click(screen.getByRole('checkbox', { name: /Restore the last session/ }));
    fireEvent.change(screen.getByLabelText('Start-up interval'), { target: { value: '1h' } });
    fireEvent.change(screen.getByLabelText('Ask before'), { target: { value: 'never' } });
    fireEvent.change(screen.getByLabelText('Messages stay'), { target: { value: 'closed' } });
    fireEvent.click(screen.getByRole('checkbox', { name: 'Alert fired' }));
    fireEvent.click(screen.getByRole('checkbox', { name: 'Long runs finished' }));
    expect(general()).toMatchObject({
      startView: 'planner',
      startTabs: { research: 'returns', planner: 'last', agents: 'home' },
      restoreSession: false,
      startInterval: '1h',
      confirm: 'never',
      toastSeconds: null,
      sounds: { alert: true, run: false, board: false },
      notify: { alerts: true, runs: true },
    });
  });

  it('the start-up symbol takes a display name in any case and shows it back (DEF3)', async () => {
    stubApi({ '/api/symbols': { body: SYMBOLS } });
    renderWithQuery(<SettingsDialog />);
    const field = screen.getByLabelText('Start-up symbol');
    await screen.findAllByRole('option', { name: /Apple/, hidden: true }); // the symbols are in
    fireEvent.change(field, { target: { value: 'spx' } });
    expect(useSettingsStore.getState().general.startSymbol).toBe('^GSPC');
    fireEvent.blur(field);
    expect(field).toHaveValue('SPX');
  });

  it('My defaults lists what was saved, edits it and deletes it with Undo', () => {
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('tab', { name: 'My defaults' }));
    expect(screen.getByText(/Nothing saved yet/)).toBeInTheDocument();
    act(() => {
      useMyDefaults.getState().save('risk', RISK);
    });
    fireEvent.change(screen.getByLabelText('Confidence'), { target: { value: '0.99' } });
    expect(useMyDefaults.getState().risk).toEqual({ ...RISK, level: 0.99 });
    fireEvent.click(screen.getByRole('button', { name: 'Delete my default: Risk tab' }));
    expect(useMyDefaults.getState().risk).toBeNull();
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useMyDefaults.getState().risk).toEqual({ ...RISK, level: 0.99 });
  });

  it('Indicators & drawings: tool options, my indicators and drawing tools, edit and delete (DEF10)', async () => {
    stubApi({ '/api/indicators': { body: INDICATORS } });
    useIndicatorPicks.setState({ favourites: ['ema'], recent: ['sma'] });
    useDrawingStore.setState({ magnet: 'off', stayInDrawing: false });
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('tab', { name: 'Indicators & drawings' }));
    expect(screen.getAllByText(/Nothing saved yet/)).toHaveLength(2);
    fireEvent.change(screen.getByLabelText('Magnet'), { target: { value: 'strong' } });
    fireEvent.click(screen.getByLabelText('Stay in drawing mode'));
    expect(useDrawingStore.getState()).toMatchObject({ magnet: 'strong', stayInDrawing: true });
    expect(await screen.findByText('Exponential Moving Average')).toBeInTheDocument();

    act(() => {
      useMyDefaults.getState().saveIndicator('ema', { params: { length: 21 }, styles: {} });
      useMyDefaults.getState().saveDrawing('rectangle', {
        line_color: '#123456',
        line_width: 3,
        line_style: 'dotted',
        fill: false,
      });
    });
    const length = screen.getByLabelText('Exponential Moving Average Length');
    fireEvent.change(length, { target: { value: '30' } });
    fireEvent.blur(length);
    expect(useMyDefaults.getState().indicators['ema']?.params).toEqual({ length: 30 });
    fireEvent.change(screen.getByLabelText('Rectangle line width'), { target: { value: '4' } });
    expect(useMyDefaults.getState().drawings.rectangle?.line_width).toBe(4);
    fireEvent.click(screen.getByRole('button', { name: 'Delete my default: Rectangle' }));
    expect(useMyDefaults.getState().drawings.rectangle).toBeUndefined();
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(useMyDefaults.getState().drawings.rectangle?.line_width).toBe(4);

    // Reset section: the options go back; favourites, recent, my defaults and the names given in
    // the Logic analyzer (LK9b) stay.
    const looks = { 'watcher:w1': { names: { '1': 'Dip' }, colors: {}, buses: {} } };
    useLaneLooks.setState({ looks });
    fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
    expect(useDrawingStore.getState()).toMatchObject({ magnet: 'off', stayInDrawing: false });
    expect(useIndicatorPicks.getState()).toMatchObject({ favourites: ['ema'], recent: ['sma'] });
    expect(useLaneLooks.getState().looks).toEqual(looks);
    useLaneLooks.setState({ looks: {} });
    expect(useMyDefaults.getState().indicators['ema']?.params).toEqual({ length: 30 });
  });

  it('Day trading sets the session clock and the exit rules (DT2, DT3)', () => {
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('tab', { name: 'Day trading' }));
    fireEvent.change(screen.getByLabelText('Flat by'), { target: { value: 'time' } });
    const time = screen.getByLabelText('My flat-by time (exchange clock, HH:MM)');
    fireEvent.change(time, { target: { value: '25:00' } });
    expect(time).toHaveAttribute('aria-invalid', 'true');
    fireEvent.blur(time);
    expect(useSettingsStore.getState().sessionClock.flat_by_time).toBe('15:55');
    fireEvent.change(time, { target: { value: '15:30' } });
    fireEvent.blur(time);
    expect(useSettingsStore.getState().sessionClock).toEqual({
      k: 2,
      flat_by: 'time',
      flat_by_time: '15:30',
    });
    const multiple = screen.getByLabelText('Stop at least × the spread');
    fireEvent.change(multiple, { target: { value: '4' } });
    fireEvent.blur(multiple);
    expect(useSettingsStore.getState().exits.spread_multiple).toBe(4);
    expect(appDefaults().day_trading.session_clock).toEqual({
      k: 2,
      flat_by: 'close',
      flat_by_time: '15:55',
    });
  });

  it('Day trading sets sizing and the pre-trade check; 0 turns a limit off (DT4, DT5)', () => {
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('tab', { name: 'Day trading' }));
    const loss = screen.getByLabelText('Max loss a trade $');
    fireEvent.change(loss, { target: { value: '80' } });
    fireEvent.blur(loss);
    const cap = screen.getByLabelText('Position cap %');
    fireEvent.change(cap, { target: { value: '0' } });
    fireEvent.blur(cap);
    const kelly = screen.getByLabelText('Kelly share %');
    fireEvent.change(kelly, { target: { value: '25' } });
    fireEvent.blur(kelly);
    expect(useSettingsStore.getState().sizing).toMatchObject({
      max_loss_usd: 80,
      position_cap_pct: null,
      kelly_fraction: 0.25,
    });
    // The ladder stays in order: moderate cannot ask for more firings than strong.
    const moderate = screen.getByLabelText('Moderate: firings');
    fireEvent.change(moderate, { target: { value: '200' } });
    fireEvent.blur(moderate);
    expect(useSettingsStore.getState().sizing.moderate_n).toBe(30);
    const end = screen.getByLabelText('Entries until (exchange clock, HH:MM)');
    fireEvent.change(end, { target: { value: '09:00' } });
    expect(end).toHaveAttribute('aria-invalid', 'true'); // before the start
    fireEvent.change(end, { target: { value: '15:45' } });
    fireEvent.blur(end);
    const trades = screen.getByLabelText('Trades a day');
    fireEvent.change(trades, { target: { value: '0' } });
    fireEvent.blur(trades);
    expect(useSettingsStore.getState().check).toMatchObject({
      window_end: '15:45',
      trades_a_day: null,
    });
    expect(appDefaults().day_trading.sizing).toMatchObject({ account: 10_000, max_loss_pct: 1 });
    expect(appDefaults().day_trading.check).toMatchObject({ day_loss_pct: 3, trades_a_day: 5 });
  });

  it('My defaults edits and deletes the exit form’s entry', () => {
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('tab', { name: 'My defaults' }));
    act(() => {
      useMyDefaults.getState().save('exits', { rule: 'percent', percent: 1, k: 2 });
    });
    fireEvent.change(screen.getByLabelText('Stop rule'), { target: { value: 'atr' } });
    expect(useMyDefaults.getState().exits).toEqual({ rule: 'atr', percent: 1, k: 2 });
    fireEvent.click(screen.getByRole('button', { name: 'Delete my default: Exit rules' }));
    expect(useMyDefaults.getState().exits).toBeNull();
  });

  it('under Ask before = Always, every My defaults delete asks first (DEF11)', () => {
    const general = useSettingsStore.getState().general;
    useSettingsStore.getState().set({ general: { ...general, confirm: 'always' } });
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('tab', { name: 'My defaults' }));
    act(() => {
      useMyDefaults.getState().save('exits', { rule: 'percent', percent: 1, k: 2 });
    });
    fireEvent.click(screen.getByRole('button', { name: 'Delete my default: Exit rules' }));
    expect(useMyDefaults.getState().exits).not.toBeNull();
    expect(useUiStore.getState().ask?.title).toBe('Delete my default for Exit rules?');
    act(() => {
      useUiStore.getState().ask?.run();
    });
    expect(useMyDefaults.getState().exits).toBeNull();
  });

  it('exports the document as JSON', async () => {
    let saved: Blob | null = null;
    vi.stubGlobal('URL', {
      ...URL,
      createObjectURL: (blob: Blob) => {
        saved = blob;
        return 'blob:x';
      },
      revokeObjectURL: () => undefined,
    });
    useThemeStore.getState().setTheme('midnight');
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('button', { name: 'Export…' }));
    await waitFor(() => {
      expect(saved).not.toBeNull();
    });
    const file = JSON.parse(await (saved as unknown as Blob).text()) as {
      app: string;
      schema_version: number;
      settings: { appearance: { theme: string } };
      templates?: unknown;
    };
    expect(file.app).toBe('ChartLab settings');
    // Of an older version it would be moved up again on import: a button taken off the rail is back.
    const models = join(import.meta.dirname, '../../../backend/app/models/settings.py');
    const current = /^SCHEMA_VERSION = (\d+)$/m.exec(readFileSync(models, 'utf8'))?.[1];
    expect(String(file.schema_version)).toBe(current);
    expect(file.settings.appearance.theme).toBe('midnight');
    // No backend to read the templates and the screens from: the settings alone, and a word
    // about both (LP11: the screens went missing without one).
    expect(file.templates).toBeUndefined();
    expect(useUiStore.getState().toast?.message).toBe(
      'Exported the settings; the templates and the saved screens could not be read (is the backend running?).',
    );
  });

  it('exports the templates beside the settings (LP6)', async () => {
    let saved: Blob | null = null;
    // Only the two blob functions: fetch's stub builds a URL.
    vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => {
      saved = blob as Blob;
      return 'blob:x';
    });
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
    stubApi({ '/api/templates': { body: { templates: [SAVED_TEMPLATE] } } });
    renderWithQuery(<SettingsDialog />);
    fireEvent.click(screen.getByRole('button', { name: 'Export…' }));
    await waitFor(() => {
      expect(saved).not.toBeNull();
    });
    const file = JSON.parse(await (saved as unknown as Blob).text()) as { templates: unknown };
    expect(file.templates).toEqual([{ name: SAVED_TEMPLATE.name, items: SAVED_TEMPLATE.items }]);
  });

  it('imports a file exported before LP6 as it is, leaving the templates alone', async () => {
    const before = readFileSync(
      join(import.meta.dirname, '../../../backend/tests/fixtures/lp6_export_before.json'),
      'utf8',
    );
    const paths: string[] = [];
    stubApi({
      '/api/settings': (url, init) => {
        paths.push(url.pathname);
        const body =
          init?.method === 'PUT'
            ? (JSON.parse(init.body as string) as { settings: unknown })
            : { settings: appDefaults() };
        return jsonResponse({ revision: 1, settings: body.settings });
      },
      '/api/templates/import': (url) => {
        paths.push(url.pathname);
        return jsonResponse({ templates: [] });
      },
    });
    renderWithQuery(<SettingsDialog />);
    const input = screen.getByLabelText('Import settings from a file');
    await userEvent.upload(input, new File([before], 'old.json', { type: 'application/json' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Settings imported.');
    });
    expect(useMyDefaults.getState().indicators['rsi']?.params).toEqual({ length: 9 });
    expect(paths).not.toContain('/api/templates/import');
  });

  it('imports the templates of a file merged by name (LP6)', async () => {
    let sent: unknown = null;
    stubApi({
      '/api/settings': (_url, init) => {
        const body =
          init?.method === 'PUT'
            ? (JSON.parse(init.body as string) as { settings: unknown })
            : { settings: appDefaults() };
        return jsonResponse({ revision: 1, settings: body.settings });
      },
      '/api/templates/import': (_url, init) => {
        sent = JSON.parse(init?.body as string);
        return jsonResponse({ templates: [SAVED_TEMPLATE] });
      },
    });
    renderWithQuery(<SettingsDialog />);
    const file = {
      app: 'ChartLab settings',
      schema_version: 3,
      settings: appDefaults(),
      templates: [
        { name: SAVED_TEMPLATE.name, items: SAVED_TEMPLATE.items },
        { name: 'Broken', items: [{ id: 'ema' }] }, // no readable item: left out, not sent
        { name: 'a/b', items: SAVED_TEMPLATE.items }, // a name the backend refuses
      ],
    };
    const input = screen.getByLabelText('Import settings from a file');
    await userEvent.upload(
      input,
      new File([JSON.stringify(file)], 's.json', { type: 'application/json' }),
    );
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe(
        'Settings and 1 template imported. 2 unreadable left out.',
      );
    });
    expect(sent).toEqual({ templates: file.templates.slice(0, 1) });
  });

  it('imports a file, and says why one is refused', async () => {
    stubApi({
      '/api/settings': (_url, init) => {
        const body =
          init?.method === 'PUT'
            ? (JSON.parse(init.body as string) as { settings: unknown })
            : { settings: appDefaults() };
        return jsonResponse({ revision: 1, settings: body.settings });
      },
    });
    renderWithQuery(<SettingsDialog />);
    const input = screen.getByLabelText('Import settings from a file');
    const doc = appDefaults();
    doc.appearance.theme = 'amber';
    const good = new File([JSON.stringify({ settings: doc })], 's.json', {
      type: 'application/json',
    });
    await userEvent.upload(input, good);
    await waitFor(() => {
      expect(useThemeStore.getState().theme).toBe('amber');
    });
    expect(useUiStore.getState().toast?.message).toBe('Settings imported.');
    await userEvent.upload(input, new File(['nope'], 'bad.json', { type: 'application/json' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('not a settings file');
  });
});
