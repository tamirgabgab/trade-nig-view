import { act, fireEvent, screen } from '@testing-library/react';

import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { ChartContextMenu } from './ChartContextMenu.tsx';
import { NUMBER_DEFAULTS } from './formatNumber.ts';
import { layoutItems } from './toolbarItems.ts';

afterEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('ChartContextMenu', () => {
  it('copies a plain number whatever the thousands separator (DEF1)', () => {
    useSettingsStore.getState().set({ numbers: { ...NUMBER_DEFAULTS, grouping: 'space' } });
    const writeText = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderWithQuery(
      <ChartContextMenu
        at={{ x: 10, y: 10, price: 6910.394 }}
        decimals={2}
        forecastBar={null}
        attrs={{ 'data-closing': undefined, inert: false }}
        onClose={() => undefined}
        onResetView={() => undefined}
        slot={0}
      />,
    );
    fireEvent.click(screen.getByRole('menuitem', { name: 'Copy price 6 910.39' }));
    expect(writeText).toHaveBeenCalledWith('6910.39');
  });

  it('opens the background of the chart it was opened on (ER5)', () => {
    renderWithQuery(
      <ChartContextMenu
        at={{ x: 10, y: 10, price: null }}
        decimals={2}
        forecastBar={null}
        attrs={{ 'data-closing': undefined, inert: false }}
        onClose={() => undefined}
        onResetView={() => undefined}
        slot={2}
      />,
    );
    fireEvent.click(screen.getByRole('menuitem', { name: 'Background of this chart…' }));
    expect(useUiStore.getState()).toMatchObject({ modal: 'chartBackdrop', backdropSlot: 2 });
  });

  it('saves the chart as the default chart, and resets it once saved (DEF4)', () => {
    const menu = () =>
      renderWithQuery(
        <ChartContextMenu
          at={{ x: 10, y: 10, price: null }}
          decimals={2}
          forecastBar={null}
          attrs={{ 'data-closing': undefined, inert: false }}
          onClose={() => undefined}
          onResetView={() => undefined}
          slot={0}
        />,
      );
    const { unmount } = menu();
    expect(screen.queryByRole('menuitem', { name: 'Reset default chart' })).toBeNull();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Save as default chart' }));
    expect(useSettingsStore.getState().chart.defaultChart).not.toBeNull();
    expect(useUiStore.getState().toast?.action?.label).toBe('Undo');
    unmount();
    menu();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Reset default chart' }));
    expect(useSettingsStore.getState().chart.defaultChart).toBeNull();
    // The Layout menu has both too.
    useUiStore.getState().toast?.action?.run();
    expect(layoutItems().map((i) => i.label)).toEqual(
      expect.arrayContaining(['Save as default chart', 'Reset default chart']),
    );
  });

  it('toggles the indexed scale (LP7)', () => {
    useChartStore.setState({ scaleMode: 'percent' });
    renderWithQuery(
      <ChartContextMenu
        at={{ x: 10, y: 10, price: null }}
        decimals={2}
        forecastBar={null}
        attrs={{ 'data-closing': undefined, inert: false }}
        onClose={() => undefined}
        onResetView={() => undefined}
        slot={0}
      />,
    );
    fireEvent.click(screen.getByRole('menuitemcheckbox', { name: 'Indexed to 100 scale' }));
    expect(useChartStore.getState().scaleMode).toBe('indexed');
  });

  it('simulates a sale of the shown symbol only while it is held (RM1)', async () => {
    const symbol = useChartStore.getState().symbol;
    // Typed by another name of the chart's symbol; a Model portfolio's is nothing to sell.
    const holdings = [
      { account_id: 1, symbol: 'Typed', chart_symbol: symbol, model: false, units: 3 },
      { account_id: 2, symbol: 'NOTHELD', chart_symbol: 'NOTHELD', model: true, units: 3 },
    ];
    stubApi({
      '/api/ledger/holdings': { body: { holdings, cash: [], balances: [], warnings: [] } },
    });
    const menu = () =>
      renderWithQuery(
        <ChartContextMenu
          at={{ x: 10, y: 10, price: null }}
          decimals={2}
          forecastBar={null}
          attrs={{ 'data-closing': undefined, inert: false }}
          onClose={() => undefined}
          onResetView={() => undefined}
          slot={0}
        />,
      );
    const { unmount } = menu();
    fireEvent.click(await screen.findByRole('menuitem', { name: `Simulate a sale of ${symbol}` }));
    expect(useUiStore.getState()).toMatchObject({ modal: 'sale', sale: { symbol } });
    unmount();
    useUiStore.setState({ modal: null, sale: null });
    act(() => {
      useChartStore.setState({ symbol: 'NOTHELD' });
    });
    menu();
    await new Promise((done) => setTimeout(done, 20));
    expect(screen.queryByRole('menuitem', { name: /^Simulate a sale/ })).toBeNull();
    useChartStore.setState({ symbol });
    vi.unstubAllGlobals();
  });
});
