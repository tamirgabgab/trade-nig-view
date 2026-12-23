import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { usePlaneStore } from '../store/planeStore.ts';
import { useSchematicStore } from '../store/schematicStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, FIRING, PRICE_ALERT } from '../test/alertsBody.ts';
import { captureDownloads } from '../test/downloads.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { AlertsPanel } from './AlertsPanel.tsx';
import { setSymbolNames } from './symbolName.ts';

const calls: { method: string; path: string; body: unknown }[] = [];

function stubAlerts(body: unknown) {
  calls.length = 0;
  stubApi({
    '/api/alerts': (_url, init) => {
      const method = init?.method ?? 'GET';
      if (method === 'GET') return jsonResponse(body);
      calls.push({ method, path: '/api/alerts', body: JSON.parse(init?.body as string) });
      return jsonResponse({ ...PRICE_ALERT, id: 'a2' }, 201);
    },
    '/api/alerts/a1': (_url, init) => {
      const method = init?.method ?? 'GET';
      calls.push({ method, path: '/api/alerts/a1', body: init?.body ?? null });
      return method === 'DELETE'
        ? Promise.resolve(new Response(null, { status: 204 }))
        : jsonResponse({ ...PRICE_ALERT, active: false });
    },
    '/api/alerts/log': (_url, init) => {
      calls.push({ method: init?.method ?? 'GET', path: '/api/alerts/log', body: null });
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
}

const requestPermission = vi.fn(() => Promise.resolve('granted'));

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  vi.stubGlobal('Notification', { permission: 'default', requestPermission });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('AlertsPanel', () => {
  it('writes a dated alert’s day in Settings › Dates’ format (DT16)', async () => {
    stubAlerts(alertsBody(1, [FIRING], [{ ...PRICE_ALERT, date: '2026-12-10' }]));
    renderWithQuery(<AlertsPanel />);
    expect(await screen.findByText('Active · only once · on 10/12/2026')).toBeInTheDocument();
  });

  it('lists the alerts and the log; a click shows the symbol, pause and delete with undo', async () => {
    stubAlerts(alertsBody(1));
    const user = userEvent.setup();
    renderWithQuery(<AlertsPanel />);
    expect(await screen.findByText('Active · only once')).toBeInTheDocument();
    const list = screen.getByRole('region', { name: 'Your alerts' });
    const log = screen.getByRole('region', { name: 'Log' });
    expect(within(log).getByText(FIRING.title)).toBeInTheDocument();
    expect(within(log).getByText(/431\.50 · bar 20\/11\/2026 · and 2 earlier bars/)).toBeVisible();

    await user.click(within(list).getByRole('button', { name: /^AAPL crossing up 200Active/ }));
    expect(useChartStore.getState().symbol).toBe('AAPL');

    await user.click(screen.getByRole('button', { name: 'Pause AAPL crossing up 200' }));
    expect(calls.at(-1)).toEqual({
      method: 'PUT',
      path: '/api/alerts/a1',
      body: '{"active":false}',
    });

    await user.click(screen.getByRole('button', { name: 'Delete AAPL crossing up 200' }));
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Deleted alert: AAPL crossing up 200');
    });
    expect(calls.at(-1)?.method).toBe('DELETE');
    useUiStore.getState().toast?.action?.run();
    await waitFor(() => {
      expect(calls.at(-1)).toEqual({
        method: 'POST',
        path: '/api/alerts',
        body: {
          symbol: 'AAPL',
          title: 'AAPL crossing up 200',
          trigger: 'once',
          active: true,
          rule: PRICE_ALERT.rule,
        },
      });
    });
  });

  it('writes the symbols’ names: an alert’s tooltip, the polled prices, a watcher’s line (FL1)', async () => {
    setSymbolNames([
      { symbol: '^GSPC', display: 'SPX' },
      { symbol: 'GBPUSD=X', display: 'GBPUSD' },
    ]);
    const alert = { ...PRICE_ALERT, symbol: '^GSPC', title: 'SPX crossing 7000' };
    const rule = { kind: 'watcher', interval: '1D', filters: { groups: [] } };
    stubAlerts({
      ...alertsBody(0, [], [alert, { ...alert, id: 'w1', title: 'Dip', rule }]),
      polled: ['^GSPC', 'GBPUSD=X'],
    });
    const user = userEvent.setup();
    renderWithQuery(<AlertsPanel />);
    const row = await screen.findByRole('button', { name: /^SPX crossing 7000/ });
    expect(row).toHaveAttribute('title', 'Show SPX on the chart');
    expect(screen.getByText(/these prices are read every 15 s: SPX, GBPUSD\.$/)).toBeVisible();
    await user.click(row);
    expect(useChartStore.getState().symbol).toBe('^GSPC');
    await user.click(screen.getByRole('tab', { name: 'Watchers' }));
    expect(screen.getByText(/^SPX · 1D bars/)).toBeVisible();
  });

  it('clears the log after a confirmation naming what goes', async () => {
    stubAlerts(alertsBody(1));
    const user = userEvent.setup();
    renderWithQuery(<AlertsPanel />);
    await user.click(await screen.findByRole('button', { name: 'Clear log' }));
    const dialog = screen.getByRole('alertdialog', { name: 'Clear the alert log?' });
    await user.click(within(dialog).getByRole('button', { name: 'Clear 1 firing' }));
    expect(calls.at(-1)).toEqual({ method: 'DELETE', path: '/api/alerts/log', body: null });
  });

  it('downloads the log with every price as the backend sent it', async () => {
    stubAlerts(alertsBody(1));
    const user = userEvent.setup();
    const files = captureDownloads();
    renderWithQuery(<AlertsPanel />);
    await user.click(await screen.findByRole('button', { name: 'Download CSV: alerts log' }));
    files.restore();
    expect(files.names()).toEqual([expect.stringMatching(/^alerts_log_\d{4}-\d{2}-\d{2}\.csv$/)]);
    const lines = (await files.text(0)).split('\r\n');
    expect(lines[0]).toBe('time,symbol,title,kind,price,bar,earlier,due,late,exchange_tz');
    // The float noise the log hides on screen is kept: full precision.
    expect(lines[1]).toMatch(/^2026-11-24T\d\d:\d\d:\d\dZ,MSFT,.*,431\.50000000000006,/);
  });

  it('without alerts offers to create one, and asks for browser notifications', async () => {
    stubAlerts(alertsBody(0, [], []));
    const user = userEvent.setup();
    renderWithQuery(<AlertsPanel />);
    expect(await screen.findByText('No alert has fired yet.')).toBeInTheDocument();
    const create = screen.getAllByRole('button', { name: 'Create alert' });
    expect(create).toHaveLength(2); // the header's and the empty state's
    await user.click(create[1] as HTMLElement);
    expect(useUiStore.getState().modal).toBe('alert');
    await user.click(screen.getByRole('button', { name: 'Allow browser notifications' }));
    expect(requestPermission).toHaveBeenCalled();
  });

  it('lists the watchers in their own tab, with Create watcher (NT2)', async () => {
    const watcher = {
      ...PRICE_ALERT,
      id: 'w1',
      symbol: '*',
      title: 'Golden cross',
      trigger: 'rearm',
      rule: {
        kind: 'watcher',
        filters: { indicators: [], groups: [] },
        interval: '1D',
        scope: { watchlist: 'Tech' },
      },
    };
    stubAlerts(alertsBody(1, [FIRING], [PRICE_ALERT, watcher]));
    const user = userEvent.setup();
    renderWithQuery(<AlertsPanel />);
    expect(await screen.findByText('AAPL crossing up 200')).toBeInTheDocument();
    expect(screen.queryByText('Golden cross')).toBeNull();
    await user.click(screen.getByRole('tab', { name: 'Watchers' }));
    const list = screen.getByRole('region', { name: 'Your watchers' });
    expect(within(list).getByText('Golden cross')).toBeInTheDocument();
    expect(within(list).getByText('watchlist Tech · 1D bars')).toBeInTheDocument();
    expect(within(list).queryByText('AAPL crossing up 200')).toBeNull();
    // LK9: its rule in lanes on the chart, whose symbol a watcher of several keeps.
    useChartStore.setState({ symbol: 'TSLA', interval: '1W' });
    await user.click(within(list).getByRole('button', { name: 'Logic analyzer: Golden cross' }));
    expect(useLaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    expect(useChartStore.getState()).toMatchObject({ symbol: 'TSLA', interval: '1D' });
    // LK10: its numbers in the Phase plane beside the chart, whose symbol and bars stay.
    useChartStore.setState({ interval: '1W' });
    await user.click(within(list).getByRole('button', { name: 'Phase plane: Golden cross' }));
    expect(usePlaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    expect(useUiStore.getState().sidebarTab).toBe('plane');
    expect(useChartStore.getState()).toMatchObject({ symbol: 'TSLA', interval: '1W' });
    // LK12: its rule as gates and wires.
    await user.click(within(list).getByRole('button', { name: 'Schematic: Golden cross' }));
    expect(useSchematicStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    expect(useUiStore.getState().sidebarTab).toBe('schematic');
    await user.click(screen.getByRole('button', { name: 'Create watcher' }));
    expect(useUiStore.getState().modal).toBe('watcher');
  });
});
