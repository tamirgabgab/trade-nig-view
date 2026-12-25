import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';

import { symbolName } from '../components/symbolName.ts';
import { ALERT_KINDS, channelsOf, type AlertKind } from '../store/notificationSettings.ts';
import { chime, notifyHidden } from '../store/notify.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  apiDelete,
  apiGet,
  apiPatch,
  apiPost,
  apiPut,
  fieldsOf,
  isRecord,
  type Schemas,
} from './client.ts';

/**
 * Alerts (G8, ADR 0082), `/api/alerts`: a price crossing a level, or a condition on the chart's
 * indicators at a bar's close, checked on the server while the app runs. The page polls the list;
 * each new firing (`seq`) shows a toast, and a browser notification while the page is hidden.
 * DT7 (ADR 0127): a time of day, the opening bell, a % move, the ORB trigger, re-arm, a date, and
 * Alert my plan (a plan's three alerts in one call). LP5 (ADR 0154): a drawing's line or zone.
 */

/** An alert to create: the server's defaults may be left out (re-arm's distance, for one). */
export type AlertBody = Omit<Schemas['AlertIn'], 'rearm_pct' | 'plan'> & {
  rearm_pct?: number;
  plan?: boolean;
};

export interface Alert {
  id: string;
  symbol: string;
  title: string;
  kind: AlertBody['rule']['kind'];
  trigger: NonNullable<AlertBody['trigger']>;
  active: boolean;
  fired: number;
  /** UTC epoch seconds of the last firing. */
  firedAt: number | null;
  /** Watched on this exchange date only (YYYY-MM-DD). */
  date: string | null;
  /** Dated: its day has passed (paused, deleted 7 days later). */
  expired: boolean;
  /** Re-arm: fired, waiting for the price back across the level. */
  disarmed: boolean;
  /** Why it is silent today, if it is. */
  note: string | null;
  /** What created it, paused or not: an undone delete posts it again. */
  body: AlertBody;
}

export interface Firing {
  seq: number;
  alertId: string;
  symbol: string;
  title: string;
  /** UTC epoch seconds. */
  time: number;
  /** The price that crossed, or the bar's close (null: a time). */
  price: number | null;
  /** Indicator alerts: the bar, as /api/bars gives times. */
  bar: string | number | null;
  /** Indicator alerts: bars before it that met the condition too, unchecked (the app was closed). */
  earlier: number;
  /** A time or the bell: the instant it was due (UTC s). */
  due: number | null;
  /** It rang after the app was closed at its time. */
  late: boolean;
  /** Its alert's kind, for its channels (NT1; null on a firing from before). */
  kind: AlertKind | null;
}

export interface Alerts {
  alerts: Alert[];
  /** Newest first. */
  log: Firing[];
  /** The newest firing's seq (0: none yet). */
  seq: number;
  /** The alerts' symbols past the stream's 30: their price is read every 15 s. */
  polled: string[];
}

const TRIGGERS = ['once', 'every', 'rearm'] as const;
const KINDS = [
  'price',
  'indicator',
  'time',
  'bell',
  'move',
  'orb',
  'break',
  'drawing',
  'watcher',
] as const;
const text = (x: unknown) => (typeof x === 'string' ? x : null);

export function parseAlert(item: unknown): Alert | null {
  if (!isRecord(item)) return null;
  const f = fieldsOf<Schemas['Alert']>(item);
  const [id, symbol, title, trigger, rule, active, fired, firedAt] = [
    f('id'),
    f('symbol'),
    f('title'),
    f('trigger'),
    f('rule'),
    f('active'),
    f('fired'),
    f('fired_at'),
  ];
  const kind = KINDS.find((k) => isRecord(rule) && k === rule['kind']);
  const how = TRIGGERS.find((t) => t === trigger);
  if (
    typeof id !== 'string' ||
    typeof symbol !== 'string' ||
    typeof title !== 'string' ||
    how === undefined ||
    !isRecord(rule) ||
    kind === undefined ||
    typeof active !== 'boolean' ||
    typeof fired !== 'number'
  ) {
    return null;
  }
  const date = text(f('date'));
  const rearm = f('rearm_pct');
  // The rule only goes back to the server (an undone delete), which validates it again.
  const body: AlertBody = {
    symbol,
    title,
    trigger: how,
    active,
    rule: rule as AlertBody['rule'],
    ...(date !== null && { date }),
    ...(how === 'rearm' && typeof rearm === 'number' && { rearm_pct: rearm }),
    ...(typeof f('telegram') === 'boolean' && { telegram: f('telegram') as boolean }),
    ...(f('plan') === true && { plan: true }), // Alert my plan's channels after an undo
    ...(isRecord(f('follow_up')) && { follow_up: f('follow_up') as Schemas['FollowUpPlan'] }),
    // The symbols paused or muted on the Watch board, after an undo and in a copy.
    ...(Array.isArray(f('paused_symbols')) && { paused_symbols: f('paused_symbols') as string[] }),
    ...(Array.isArray(f('muted_symbols')) && { muted_symbols: f('muted_symbols') as string[] }),
  };
  const at = typeof firedAt === 'number' ? firedAt : null;
  return {
    id,
    symbol,
    title,
    kind,
    trigger: how,
    active,
    fired,
    firedAt: at,
    date,
    expired: f('expired') === true,
    disarmed: f('disarmed') === true,
    note: text(f('note')),
    body,
  };
}

function parseFiring(item: unknown): Firing | null {
  if (!isRecord(item)) return null;
  const f = fieldsOf<Schemas['Fired']>(item);
  const [seq, alertId, symbol, title, time, price, bar, earlier] = [
    f('seq'),
    f('alert_id'),
    f('symbol'),
    f('title'),
    f('time'),
    f('price'),
    f('bar'),
    f('earlier'),
  ];
  if (
    typeof seq !== 'number' ||
    typeof alertId !== 'string' ||
    typeof symbol !== 'string' ||
    typeof title !== 'string' ||
    typeof time !== 'number' ||
    (typeof price !== 'number' && price !== null && price !== undefined) ||
    typeof earlier !== 'number'
  ) {
    return null;
  }
  const at = typeof bar === 'string' || typeof bar === 'number' ? bar : null;
  const due = f('due');
  return {
    seq,
    alertId,
    symbol,
    title,
    time,
    price: price ?? null,
    bar: at,
    earlier,
    due: typeof due === 'number' ? due : null,
    late: f('late') === true,
    kind: ALERT_KINDS.find(([k]) => k === f('kind'))?.[0] ?? null,
  };
}

export function parseAlerts(body: unknown): Alerts {
  if (isRecord(body)) {
    const f = fieldsOf<Schemas['Alerts']>(body);
    const [list, log, seq, polled] = [f('alerts'), f('log'), f('seq'), f('polled')];
    if (Array.isArray(list) && Array.isArray(log) && typeof seq === 'number') {
      const alerts = list.map(parseAlert);
      const firings = log.map(parseFiring);
      if (alerts.every((a) => a !== null) && firings.every((x) => x !== null)) {
        const slow = Array.isArray(polled) ? polled.filter((p) => typeof p === 'string') : [];
        return { alerts, log: firings, seq, polled: slow };
      }
    }
  }
  throw new Error('Unexpected /api/alerts response');
}

export const ALERTS_KEY = ['alerts'];

/** The alerts and their log, polled every Settings › Day trading › Alerts › Screen refresh
 *  (DEF8): one query for the panel and the notifications. */
export function useAlerts(enabled = true) {
  const every = useSettingsStore((s) => s.alerts.screen_refresh_s) * 1000;
  return useQuery({
    queryKey: ALERTS_KEY,
    queryFn: ({ signal }) => apiGet('/alerts', parseAlerts, { signal }),
    refetchInterval: every,
    refetchIntervalInBackground: true, // a hidden window rings and notifies too (FL1)
    enabled,
  });
}

export type PlanBody = Schemas['PlanAlertsIn'];

export interface Planned {
  /** The exchange date the three are watched on. */
  day: string;
  /** What is already true (silent today). */
  notes: string[];
}

function parsePlanned(body: unknown): Planned {
  if (isRecord(body)) {
    const f = fieldsOf<Schemas['PlanAlerts']>(body);
    const [day, notes] = [f('day'), f('notes')];
    if (typeof day === 'string' && Array.isArray(notes)) {
      return { day, notes: notes.filter((n) => typeof n === 'string') };
    }
  }
  throw new Error('Unexpected /api/alerts/plan response');
}

function created(body: unknown): Alert {
  const alert = parseAlert(body);
  if (alert === null) throw new Error('Unexpected /api/alerts response');
  return alert;
}

function createdAll(body: unknown): Alert[] {
  const made = isRecord(body) ? fieldsOf<Schemas['AlertBatch']>(body)('alerts') : null;
  if (!Array.isArray(made)) throw new Error('Unexpected /api/alerts/batch response');
  return made.map(created);
}

/** Create, change, pause or resume, delete, clear the log; the list reloads after each. */
export function useAlertActions() {
  return alertActions(useQueryClient());
}

/** `useAlertActions` outside a component (the drawings' removal, LP5). */
export function alertActions(client: QueryClient) {
  const after = <T>(request: Promise<T>) =>
    request.finally(() => void client.invalidateQueries({ queryKey: ALERTS_KEY }));
  const path = (id: string) => `/alerts/${encodeURIComponent(id)}`;
  return {
    /** The alert as armed: its note says why it is silent today, if it is. */
    create: (body: AlertBody) => after(apiPost('/alerts', body, created)),
    /** One alert each for several symbols (WV3), all or none. */
    createAll: (alerts: AlertBody[]) => after(apiPost('/alerts/batch', { alerts }, createdAll)),
    plan: (body: PlanBody) => after(apiPost('/alerts/plan', body, parsePlanned)),
    /** Change a price alert in place (QW3), shown changed at once and put back if it is not
     *  saved: a dragged line never jumps back while the server answers. */
    update: async (id: string, body: AlertBody) => {
      await client.cancelQueries({ queryKey: ALERTS_KEY }); // an older answer would undo it
      const show = (to: (alert: Alert) => Alert) => {
        client.setQueryData<Alerts>(
          ALERTS_KEY,
          (now) => now && { ...now, alerts: now.alerts.map((a) => (a.id === id ? to(a) : a)) },
        );
      };
      const old = client.getQueryData<Alerts>(ALERTS_KEY)?.alerts.find((a) => a.id === id);
      show((a) => ({ ...a, title: body.title, body }));
      try {
        return await after(apiPatch(path(id), body, created));
      } catch (e) {
        show((a) => old ?? a);
        throw e;
      }
    },
    removeExpired: () => after(apiDelete('/alerts/expired')),
    setActive: (id: string, active: boolean) =>
      after(apiPut(path(id), { active }, () => undefined)),
    remove: (id: string) => after(apiDelete(path(id))),
    clearLog: () => after(apiDelete('/alerts/log')),
  };
}

/** The alerts on these drawings of `symbol` (LP5), from the list last read. */
export function drawingAlerts(
  client: QueryClient,
  symbol: string | null,
  ids: ReadonlySet<string>,
): Alert[] {
  const alerts = client.getQueryData<Alerts>(ALERTS_KEY)?.alerts ?? [];
  return alerts.filter(
    (a) => a.symbol === symbol && a.body.rule.kind === 'drawing' && ids.has(a.body.rule.drawing_id),
  );
}

/** Each new firing on its kind's channels (NT1): a toast, its sound (DEF3), and a browser notification while the page is hidden (each firing's
 *  `tag` is the same in every tab, so the browser shows it once). */
export function useAlertFirings(): void {
  const data = useAlerts().data;
  const seen = useRef<number | null>(null);
  useEffect(() => {
    if (data === undefined) return;
    const last = seen.current;
    seen.current = data.seq;
    if (last === null || data.seq <= last) return; // the first answer is where the page starts
    const fresh = data.log.filter((f) => f.seq > last);
    // Each kind's channels (Settings › Notifications, NT1); General's switches still apply.
    const settings = useSettingsStore.getState().notifications;
    const on = (channel: 'app' | 'sound' | 'browser') =>
      fresh.filter((f) => channelsOf(settings, f.kind)[channel]);
    const shown = on('app');
    const newest = shown[0];
    if (newest !== undefined) {
      const more = shown.length > 1 ? ` (and ${String(shown.length - 1)} more)` : '';
      useUiStore.getState().showToast(`Alert: ${newest.title}${more}`);
    }
    const rung = on('sound')[0];
    if (rung !== undefined) chime('alert', rung.seq);
    for (const f of on('browser'))
      void notifyHidden(
        'alerts',
        `ChartLab alert: ${symbolName(f.symbol)}`,
        f.title,
        `chartlab-alert-${String(f.seq)}`,
      );
  }, [data]);
}
