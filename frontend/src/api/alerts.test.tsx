import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

import { NOTIFICATION_DEFAULTS } from '../store/notificationSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, FIRING, PRICE_ALERT } from '../test/alertsBody.ts';
import { stubApi } from '../test/render.tsx';
import { parseAlerts, useAlertFirings, useAlerts } from './alerts.ts';

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  useSettingsStore.setState({ notifications: NOTIFICATION_DEFAULTS });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('parseAlerts', () => {
  it('reads the alerts, keeping what created each one, and the log', () => {
    const got = parseAlerts(alertsBody(1));
    expect(got.seq).toBe(1);
    expect(got.alerts[0]).toMatchObject({ id: 'a1', kind: 'price', firedAt: null });
    expect(got.alerts[0]?.body).toEqual({
      symbol: 'AAPL',
      title: 'AAPL crossing up 200',
      trigger: 'once',
      active: true,
      rule: PRICE_ALERT.rule,
    });
    expect(got.log[0]).toMatchObject({ seq: 1, alertId: 'a0', bar: '2026-11-20', earlier: 2 });
  });

  it('reads the DT7 fields: a date, expired, re-arm, a note, a late time with no price', () => {
    const dated = { ...PRICE_ALERT, trigger: 'rearm', rearm_pct: 0.5, date: '2026-11-20',
      expired: true, disarmed: true, note: 'Already above the level' }; // prettier-ignore
    const time = { ...FIRING, price: null, due: 1_763_650_800, late: true };
    const got = parseAlerts({ ...alertsBody(1, [time], [dated]), polled: ['AAPL', 7] });
    expect(got.alerts[0]).toMatchObject({
      date: '2026-11-20',
      expired: true,
      disarmed: true,
      note: 'Already above the level',
    });
    expect(got.alerts[0]?.body).toMatchObject({ date: '2026-11-20', rearm_pct: 0.5 });
    expect(got.log[0]).toMatchObject({ price: null, due: 1_763_650_800, late: true });
    expect(got.polled).toEqual(['AAPL']);
  });

  it.each([
    ['no seq', { alerts: [], log: [] }],
    ['an unknown trigger', alertsBody(0, [], [{ ...PRICE_ALERT, trigger: 'twice' }])],
    ['a rule of no kind', alertsBody(0, [], [{ ...PRICE_ALERT, rule: { level: 1 } }])],
    ['a firing of a price not a number', alertsBody(1, [{ ...FIRING, price: '1' }])],
  ])('rejects %s', (_, body) => {
    expect(() => parseAlerts(body)).toThrow('Unexpected /api/alerts response');
  });
});

describe('useAlertFirings', () => {
  it('starts from the log it finds, then shows each new firing', async () => {
    let body = alertsBody(1);
    stubApi({ '/api/alerts': () => Promise.resolve(Response.json(body)) });
    const shown = vi.fn();
    vi.stubGlobal('Notification', Object.assign(shown, { permission: 'granted' }) as unknown);
    const client = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    renderHook(
      () => {
        useAlertFirings();
        return useAlerts();
      },
      { wrapper },
    );
    await waitFor(() => {
      expect(client.getQueryData(['alerts'])).toBeDefined();
    });
    expect(useUiStore.getState().toast).toBeNull(); // what fired before the page opened

    const second = { ...FIRING, seq: 2, title: 'AAPL crossing up 200' };
    const third = { ...FIRING, seq: 3, title: 'TSLA crossing 300' };
    body = alertsBody(3, [third, second, FIRING]);
    Object.defineProperty(document, 'hidden', { configurable: true, value: true });
    await client.refetchQueries({ queryKey: ['alerts'] });
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Alert: TSLA crossing 300 (and 1 more)');
    });
    // One browser notification per firing, tagged by its seq (every tab shows it once).
    expect(shown).toHaveBeenCalledTimes(2);
    expect(shown).toHaveBeenCalledWith('ChartLab alert: MSFT', {
      body: 'TSLA crossing 300',
      tag: 'chartlab-alert-3',
    });
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
  });
});

describe('useAlertFirings on each kind’s channels (NT1)', () => {
  it('a kind turned off in the app and the browser shows neither', async () => {
    const off = { app: false, sound: false, browser: false, telegram: true };
    const n = NOTIFICATION_DEFAULTS;
    useSettingsStore.setState({ notifications: { ...n, channels: { ...n.channels, time: off } } });
    let body = alertsBody(1);
    stubApi({ '/api/alerts': () => Promise.resolve(Response.json(body)) });
    const shown = vi.fn();
    vi.stubGlobal('Notification', Object.assign(shown, { permission: 'granted' }) as unknown);
    const client = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    renderHook(
      () => {
        useAlertFirings();
        return useAlerts();
      },
      { wrapper },
    );
    await waitFor(() => {
      expect(client.getQueryData(['alerts'])).toBeDefined();
    });
    const time = { ...FIRING, seq: 2, title: 'AAPL 15:55', kind: 'time' };
    const price = { ...FIRING, seq: 3, title: 'TSLA crossing 300', kind: 'price' };
    body = alertsBody(3, [price, time, FIRING]);
    Object.defineProperty(document, 'hidden', { configurable: true, value: true });
    await client.refetchQueries({ queryKey: ['alerts'] });
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Alert: TSLA crossing 300');
    });
    expect(shown).toHaveBeenCalledTimes(1);
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
  });
});
