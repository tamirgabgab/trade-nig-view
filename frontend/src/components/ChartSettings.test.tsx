import { fireEvent, screen } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { CHART_DEFAULTS } from '../store/chartDefaults.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { resetSettingsSync } from '../store/settingsSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useThemeStore } from '../store/themeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { SettingsDialog } from './SettingsDialog.tsx';

beforeEach(() => {
  localStorage.clear();
  resetSettingsSync();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useUiStore.setState({ modal: 'settings', toast: null, ask: null });
});

function open() {
  renderWithQuery(<SettingsDialog />);
  fireEvent.click(screen.getByRole('tab', { name: 'Chart' }));
}

const chart = () => useSettingsStore.getState().chart;

describe('Settings › Chart (DEF4)', () => {
  it("leaves the candles' colours to Terminal mode while it is on (ER6)", () => {
    useSettingsStore.getState().set({ upColor: '#00aa00', terminalMode: true });
    useThemeStore.getState().setTheme('amber');
    open();
    expect(screen.getByLabelText('Up')).toBeDisabled();
    expect(screen.getByLabelText('Down')).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Reset colors' })).toBeDisabled();
    expect(screen.getByText(/Terminal mode draws the candles in amber/)).toBeInTheDocument();
    expect(useSettingsStore.getState().upColor).toBe('#00aa00'); // kept for later
    useThemeStore.getState().setTheme('dark');
  });

  it('shows today’s look, and each change applies at once', () => {
    open();
    expect(screen.getByRole('combobox', { name: 'Grid lines' })).toHaveValue('both');
    expect(screen.getByRole('spinbutton', { name: 'Bars at opening' })).toHaveValue(150);
    expect(screen.getByRole('spinbutton', { name: 'Split, columns %' })).toHaveValue(50);
    fireEvent.change(screen.getByRole('combobox', { name: 'Grid lines' }), {
      target: { value: 'off' },
    });
    fireEvent.change(screen.getByRole('combobox', { name: 'Crosshair' }), {
      target: { value: 'ohlc' },
    });
    fireEvent.change(screen.getByRole('combobox', { name: 'Legend values' }), {
      target: { value: 'change' },
    });
    const bars = screen.getByRole('spinbutton', { name: 'Bars at opening' });
    fireEvent.change(bars, { target: { value: '300' } });
    fireEvent.blur(bars);
    const split = screen.getByRole('spinbutton', { name: 'Split, columns %' });
    fireEvent.change(split, { target: { value: '60' } });
    fireEvent.blur(split);
    fireEvent.click(screen.getByRole('checkbox', { name: /Countdown/ }));
    fireEvent.click(screen.getByRole('checkbox', { name: /Extended hours/ }));
    fireEvent.click(screen.getByRole('checkbox', { name: /Small chart/ }));
    fireEvent.click(screen.getByRole('checkbox', { name: 'Navigator under the chart' }));
    expect(chart()).toMatchObject({
      grid: 'off',
      crosshair: 'ohlc',
      legend: 'change',
      barsAtOpen: 300,
      split: { columns: 600, rows: 500 },
      countdown: true,
      navigator: false,
      extended: true,
      smallChart: null,
    });
  });

  it('sets the volume profile’s rows, value area and width (DEF12)', () => {
    open();
    for (const [name, value] of [
      ['Profile rows', '40'],
      ['Value area %', '80'],
      ['Visible range profile width %', '35'],
    ] as const) {
      const field = screen.getByRole('spinbutton', { name });
      fireEvent.change(field, { target: { value } });
      fireEvent.blur(field);
    }
    expect(chart().profile).toEqual({ rows: 40, valueAreaPct: 80, widthPct: 35 });
  });

  it('refuses a value out of its limits', () => {
    open();
    const margin = screen.getByRole('spinbutton', { name: 'Right margin (bars)' });
    fireEvent.change(margin, { target: { value: '80' } });
    fireEvent.blur(margin);
    expect(chart().rightMargin).toBe(5);
  });

  it('Save as default chart keeps the active chart, editable here; Undo takes it back', () => {
    useChartStore.setState({ interval: '1h', chartType: 'line', scaleMode: 'log' });
    useIndicatorStore.getState().add('ema', { length: 9 });
    open();
    expect(screen.getByText(/No default chart/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Save as default chart' }));
    expect(chart().defaultChart).toMatchObject({
      interval: '1h',
      chartType: 'line',
      scaleMode: 'log',
      indicators: [{ id: 'ema', params: { length: 9 } }],
    });
    fireEvent.change(screen.getByRole('combobox', { name: 'Default chart interval' }), {
      target: { value: '1D' },
    });
    expect(chart().defaultChart?.interval).toBe('1D');
    fireEvent.click(screen.getByRole('button', { name: /Remove .* from the default chart/ }));
    expect(chart().defaultChart?.indicators).toEqual([]);
    // The Undo of the save: no default chart again.
    useSettingsStore.getState().set({ chart: CHART_DEFAULTS });
    fireEvent.click(screen.getByRole('button', { name: 'Save as default chart' }));
    useUiStore.getState().toast?.action?.run();
    expect(chart().defaultChart).toBeNull();
  });

  it('Reset default chart asks first under Always, and Undo puts it back', () => {
    const general = useSettingsStore.getState().general;
    useSettingsStore.getState().set({ general: { ...general, confirm: 'always' } });
    open();
    fireEvent.click(screen.getByRole('button', { name: 'Save as default chart' }));
    const saved = chart().defaultChart;
    fireEvent.click(screen.getByRole('button', { name: 'Reset default chart' }));
    expect(chart().defaultChart).toEqual(saved);
    useUiStore.getState().ask?.run();
    expect(chart().defaultChart).toBeNull();
    useUiStore.getState().toast?.action?.run();
    expect(chart().defaultChart).toEqual(saved);
  });

  it('Reset section resets the default chart too, with Undo', () => {
    open();
    fireEvent.click(screen.getByRole('button', { name: 'Save as default chart' }));
    const saved = chart().defaultChart;
    fireEvent.click(screen.getByRole('button', { name: 'Reset section' }));
    expect(chart().defaultChart).toBeNull();
    useUiStore.getState().toast?.action?.run();
    expect(chart().defaultChart).toEqual(saved);
  });
});

describe('Settings › Chart, the real trades (XY16)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('has a switch per real account under My real trades, a Model portfolio not among them', async () => {
    stubApi({
      '/api/ledger/accounts': {
        body: [
          { id: 1, name: 'Leumi', currency: 'ILS', kind: 'brokerage' },
          { id: 2, name: 'Theory', currency: 'ILS', kind: 'model' },
        ],
      },
    });
    open();
    expect(screen.getByRole('checkbox', { name: 'My real trades and average cost' })).toBeChecked();
    const leumi = await screen.findByRole('checkbox', { name: 'Leumi' });
    expect(screen.queryByRole('checkbox', { name: 'Theory' })).toBeNull();
    fireEvent.click(leumi);
    expect(chart().marks.ledgerOff).toEqual([1]);
    fireEvent.click(leumi);
    expect(chart().marks.ledgerOff).toEqual([]);
    fireEvent.click(screen.getByRole('checkbox', { name: 'My real trades and average cost' }));
    expect(chart().marks.ledger).toBe(false);
    expect(screen.queryByRole('checkbox', { name: 'Leumi' })).toBeNull();
  });
});
