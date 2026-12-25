import { QueryClient } from '@tanstack/react-query';
import { fireEvent, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { ALERTS_KEY, parseAlerts } from '../api/alerts.ts';
import { newDrawing } from '../drawings/manager.ts';
import type { DrawingType } from '../drawings/types.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { AlertDialog } from './AlertDialog.tsx';
import { AlertForm } from './AlertForm.tsx';
import { ChartContextMenu } from './ChartContextMenu.tsx';
import { DrawingFloatToolbar } from './DrawingFloatToolbar.tsx';
import { removeDrawing, setDrawingFlush } from './drawingRemoval.ts';
import { PendingAsk } from './PendingAsk.tsx';
import { RemoveConfirm } from './RemoveConfirm.tsx';

/** LP5 (ADR 0154): alerts on drawings in the UI. */
const sent: { method: string; path: string; body: unknown }[] = [];
const flush = vi.fn(() => Promise.resolve());

const ANCHOR = { time: 1_795_132_800, price: 200 };
const put = (type: DrawingType, id = 'd1') => {
  const count = type === 'parallel_channel' ? 3 : type.startsWith('horizontal') ? 1 : 2;
  const drawing = newDrawing(
    type,
    Array.from({ length: count }, () => ANCHOR),
    id,
  );
  useDrawingStore.getState().load('AAPL', 1, [drawing]);
  useDrawingStore.getState().select(id);
  return drawing;
};

const DRAWING_ALERT = {
  ...PRICE_ALERT,
  id: 'a7',
  title: 'Trend line, AAPL 1D: crossing',
  rule: { kind: 'drawing', drawing_id: 'd1', interval: '1D', direction: 'crossing' },
};

beforeEach(() => {
  sent.length = 0;
  flush.mockClear();
  setDrawingFlush(flush);
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'AAPL', interval: '1D' });
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useDrawingStore.setState(useDrawingStore.getInitialState());
  stubApi({
    '/api/alerts': (url, init) => {
      const method = init?.method;
      if (method === undefined) return jsonResponse({ alerts: [DRAWING_ALERT], log: [], seq: 0 });
      sent.push({ method, path: url.pathname, body: init?.body });
      return jsonResponse({ ...DRAWING_ALERT, id: 'new' }, 201);
    },
    '/api/alerts/a7': (url, init) => {
      sent.push({ method: init?.method ?? 'GET', path: url.pathname, body: null });
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
});

afterEach(() => {
  setDrawingFlush(null);
  vi.unstubAllGlobals();
});

describe('Add alert on a drawing', () => {
  it('shows in the floating toolbar for the drawings an alert can follow only', () => {
    put('trend_line');
    const { unmount } = renderWithQuery(<DrawingFloatToolbar />);
    fireEvent.click(screen.getByRole('button', { name: 'Add alert' }));
    expect(useUiStore.getState()).toMatchObject({ modal: 'alert', alertDrawing: 'd1' });
    unmount();
    put('fib_retracement');
    renderWithQuery(<DrawingFloatToolbar />);
    expect(screen.queryByRole('button', { name: 'Add alert' })).toBeNull();
  });

  it('starts the chart menu with the selected drawing (a right click selects it)', () => {
    put('ray');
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
    const items = screen.getAllByRole('menuitem');
    expect(items[0]).toHaveTextContent('Add alert on Ray');
    fireEvent.click(items[0] as HTMLElement);
    expect(useUiStore.getState().alertDrawing).toBe('d1');
  });

  it('opens the form on the drawing and names it in the title', async () => {
    put('trend_line');
    useChartStore.setState({ scaleMode: 'log' });
    useUiStore.getState().openDrawingAlert('d1');
    const user = userEvent.setup();
    renderWithQuery(<AlertForm attrs={undefined} />);
    expect(screen.getByLabelText('Watch')).toHaveValue('drawing');
    expect(screen.getByRole('option', { name: 'Trend line' })).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Condition'), 'crossing_up');
    await user.click(screen.getByRole('checkbox', { name: 'At bar close (1D)' }));
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(flush).toHaveBeenCalled(); // the server reads the drawing as saved
    expect(sent.map((s) => JSON.parse(s.body as string) as unknown)).toEqual([
      {
        symbol: 'AAPL',
        title: 'Trend line, AAPL 1D: crossing up at bar close',
        trigger: 'once',
        active: true,
        rule: {
          kind: 'drawing',
          drawing_id: 'd1',
          direction: 'crossing_up',
          interval: '1D',
          extended: false,
          log: true,
          close: true,
        },
      },
    ]);
  });

  it("is on the chart's symbol after an alert opened from a list, too (FL1)", () => {
    put('trend_line');
    useUiStore.getState().openModal('alert', 'MSFT');
    useUiStore.getState().openDrawingAlert('d1');
    renderWithQuery(<AlertDialog />);
    expect(screen.getByRole('dialog', { name: 'Create alert on AAPL' })).toBeInTheDocument();
    expect(screen.getByLabelText('Watch')).toHaveValue('drawing');
  });

  it('offers no drawing alert on a chart under a minute, and says why', () => {
    put('trend_line');
    useChartStore.setState({ interval: '5s' });
    useUiStore.getState().openDrawingAlert('d1');
    renderWithQuery(<AlertForm attrs={undefined} />);
    expect(screen.getByLabelText('Watch')).toHaveValue('price');
    expect(screen.queryByRole('option', { name: 'Trend line' })).toBeNull();
    expect(screen.getByText(/A drawing alert needs a chart of 1m or longer/)).toBeInTheDocument();
  });

  it('asks for a channel edge, and a rectangle rings on entering or exiting, without re-arm', () => {
    put('parallel_channel');
    useUiStore.getState().openDrawingAlert('d1');
    const { unmount } = renderWithQuery(<AlertForm attrs={undefined} />);
    expect(screen.getByLabelText('Edge')).toHaveValue('upper');
    expect(screen.getByRole('option', { name: /Re-arm/ })).toBeInTheDocument();
    unmount();
    put('rectangle');
    useUiStore.getState().openDrawingAlert('d1');
    renderWithQuery(<AlertForm attrs={undefined} />);
    expect(screen.queryByLabelText('Edge')).toBeNull();
    expect(screen.getByRole('option', { name: 'Entering or exiting' })).toBeInTheDocument();
    expect(screen.queryByRole('option', { name: /Re-arm/ })).toBeNull();
  });
});

describe('Removing a drawing with an alert', () => {
  const client = () => {
    const c = new QueryClient();
    c.setQueryData(ALERTS_KEY, parseAlerts({ alerts: [DRAWING_ALERT], log: [], seq: 0 }));
    return c;
  };
  const ask = () => {
    renderWithQuery(<PendingAsk />);
  };

  it('asks under Confirm: Never too, and Delete both deletes the alert; Undo posts it again', async () => {
    useSettingsStore.getState().set({
      general: { ...useSettingsStore.getState().general, confirm: 'never' },
    });
    put('trend_line');
    removeDrawing(client(), 'd1', 'Trend line');
    ask();
    expect(screen.getByText('Delete Trend line and its alert?')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Delete both' }));
    expect(useDrawingStore.getState().drawings).toEqual([]);
    await vi.waitFor(() => {
      expect(sent).toEqual([{ method: 'DELETE', path: '/api/alerts/a7', body: null }]);
    });
    useUiStore.getState().toast?.action?.run();
    expect(useDrawingStore.getState().drawings.map((d) => d.id)).toEqual(['d1']);
    await vi.waitFor(() => {
      expect(sent.at(-1)?.method).toBe('POST');
    });
    expect(flush).toHaveBeenCalled(); // the drawing is saved before its alert comes back
  });

  it('Delete the drawing only keeps the alert (the server pauses it)', () => {
    put('trend_line');
    removeDrawing(client(), 'd1', 'Trend line');
    ask();
    fireEvent.click(screen.getByRole('button', { name: 'Delete Trend line only' }));
    expect(useDrawingStore.getState().drawings).toEqual([]);
    expect(sent).toEqual([]);
    expect(useUiStore.getState().toast?.message).toBe('Removed Trend line; 1 alert paused');
    useUiStore.getState().toast?.action?.run();
    expect(useDrawingStore.getState().drawings.map((d) => d.id)).toEqual(['d1']);
  });

  it('Cancel keeps both, and a drawing without an alert asks as before', () => {
    put('trend_line');
    removeDrawing(client(), 'd1', 'Trend line');
    ask();
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(useDrawingStore.getState().drawings).toHaveLength(1);
    put('ray', 'd2');
    removeDrawing(client(), 'd2', 'Ray'); // Confirm's default: a single removal goes at once
    expect(useUiStore.getState().ask).toBeNull();
    expect(useUiStore.getState().toast?.message).toBe('Removed Ray');
  });

  it('Remove all drawings names their alerts and asks under Never too', async () => {
    useSettingsStore.getState().set({
      general: { ...useSettingsStore.getState().general, confirm: 'never' },
    });
    put('trend_line');
    useUiStore.getState().openModal('removeDrawings');
    renderWithQuery(<RemoveConfirm views={[]} />);
    fireEvent.click(
      await screen.findByRole('button', { name: 'Remove 1 drawing, keep the alerts' }),
    );
    expect(useDrawingStore.getState().drawings).toEqual([]);
    expect(sent.filter((s) => s.method === 'DELETE')).toEqual([]);
    expect(useUiStore.getState().toast?.message).toBe('Removed 1 drawing');
  });
});
