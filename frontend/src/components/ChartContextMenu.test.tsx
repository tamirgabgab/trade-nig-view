import { act, fireEvent, screen, waitFor } from '@testing-library/react';

import { parseAlerts, type Alert } from '../api/alerts.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useCursorStore } from '../store/cursorStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ChartContextMenu } from './ChartContextMenu.tsx';
import { NUMBER_DEFAULTS } from './formatNumber.ts';
import { layoutItems } from './toolbarItems.ts';

afterEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('ChartContextMenu', () => {
  describe('alerts (QW3)', () => {
    const labels = (alert: Alert | null, price: number | null, live = true) => {
      const { unmount } = renderWithQuery(
        <ChartContextMenu
          at={{ x: 10, y: 10, price }}
          decimals={2}
          alert={alert}
          live={live}
          bar={null}
          forecastBar={null}
          attrs={{ 'data-closing': undefined, inert: false }}
          onClose={() => undefined}
          onResetView={() => undefined}
          slot={0}
        />,
      );
      const named = screen.getAllByRole('menuitem').map((i) => i.textContent);
      return { alerts: named.filter((n) => n.includes('alert at')), unmount };
    };
    const alertOf = (over: object = {}) =>
      parseAlerts(alertsBody(1, [], [{ ...PRICE_ALERT, ...over }])).alerts[0] ?? null;

    it('creates one at the price under the click, by the form', () => {
      expect(labels(null, 22.2549).alerts).toEqual(['Create alert at 22.25']);
      fireEvent.click(screen.getByRole('menuitem', { name: 'Create alert at 22.25' }));
      expect(useUiStore.getState()).toMatchObject({ modal: 'alert', alertSeed: 22.25 });
    });

    it('creates it at the symbol’s tick when fewer digits are shown (QW7)', () => {
      useSettingsStore.getState().set({
        numbers: { ...NUMBER_DEFAULTS, price: 'fixed', priceDigits: 0 },
      });
      expect(labels(null, 22.2549).alerts).toEqual(['Create alert at 22']);
      fireEvent.click(screen.getByRole('menuitem', { name: 'Create alert at 22' }));
      expect(useUiStore.getState()).toMatchObject({ modal: 'alert', alertSeed: 22.25 });
    });

    it('creates none in a replay, below the price pane or below zero', () => {
      for (const [price, live] of [
        [22, false],
        [null, true],
        [-3, true],
      ] as const) {
        const { alerts, unmount } = labels(null, price, live);
        expect(alerts).toEqual([]);
        unmount();
      }
    });

    it('edits, pauses or deletes the one whose line is under the click', async () => {
      const paused: unknown[] = [];
      stubApi({
        '/api/alerts/a1': (_url, init) => {
          paused.push([init?.method, JSON.parse(init?.body as string)]);
          return jsonResponse(PRICE_ALERT);
        },
      });
      const alert = alertOf();
      expect(labels(alert, 201).alerts).toEqual([
        'Edit alert at 200.00',
        'Pause alert at 200.00',
        'Delete alert at 200.00',
      ]);
      fireEvent.click(screen.getByRole('menuitem', { name: 'Edit alert at 200.00' }));
      expect(useUiStore.getState()).toMatchObject({ modal: 'alert', alertSeed: alert });
      fireEvent.click(screen.getByRole('menuitem', { name: 'Pause alert at 200.00' }));
      await waitFor(() => {
        expect(useUiStore.getState().toast).toMatchObject({
          message: 'Paused alert: AAPL crossing up 200',
          action: { label: 'Undo' },
        });
      });
      expect(paused).toEqual([['PUT', { active: false }]]);
      vi.unstubAllGlobals();
    });

    it("a trade plan's keeps the plan's level: no Edit", () => {
      expect(labels(alertOf({ plan: true }), 200).alerts).toEqual([
        'Pause alert at 200.00',
        'Delete alert at 200.00',
      ]);
    });
  });

  it('copies a plain number whatever the thousands separator (DEF1)', () => {
    useSettingsStore.getState().set({ numbers: { ...NUMBER_DEFAULTS, grouping: 'space' } });
    const writeText = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderWithQuery(
      <ChartContextMenu
        at={{ x: 10, y: 10, price: 6910.394 }}
        decimals={2}
        alert={null}
        live
        bar={null}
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
        alert={null}
        live
        bar={null}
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
          alert={null}
          live
          bar={null}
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
        alert={null}
        live
        bar={null}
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

  it('places a cursor on the bar under the click and opens the Data window (WV2)', () => {
    useCursorStore.getState().clear();
    const menu = (bar: string | null) => {
      const { unmount } = renderWithQuery(
        <ChartContextMenu
          at={{ x: 10, y: 10, price: null }}
          decimals={2}
          alert={null}
          live
          bar={bar}
          forecastBar={null}
          attrs={{ 'data-closing': undefined, inert: false }}
          onClose={() => undefined}
          onResetView={() => undefined}
          slot={0}
        />,
      );
      return unmount;
    };
    let close = menu(null);
    expect(screen.queryByRole('menuitem', { name: /cursor/ })).toBeNull();
    close();
    close = menu('2026-03-10');
    expect(screen.queryByRole('menuitem', { name: 'Remove the cursors' })).toBeNull();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Place cursor B here' }));
    expect(useCursorStore.getState()).toMatchObject({ A: null, B: '2026-03-10' });
    expect(useUiStore.getState().sidebarTab).toBe('data');
    close();
    menu('2026-03-10');
    fireEvent.click(screen.getByRole('menuitem', { name: 'Remove the cursors' }));
    expect(useCursorStore.getState()).toMatchObject({ A: null, B: null });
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
          alert={null}
          live
          bar={null}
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
