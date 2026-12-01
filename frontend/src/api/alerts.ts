import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { apiDelete, apiGet, apiPost, apiPut, fieldsOf, isRecord, type Schemas } from './client.ts';

/**
 * Alerts (G8, ADR 0081), `/api/alerts`: a price crossing a level, or a condition on the chart's
 * indicators at a bar's close, checked on the server while the app runs. The page polls the list;
 * each new firing (`seq`) shows a toast, and a browser notification while the page is hidden.
 */

export type AlertBody = Schemas['AlertIn'];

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
  /** What created it: an undone delete posts it again. */
  body: AlertBody;
}

export interface Firing {
  seq: number;
  alertId: string;
  symbol: string;
  title: string;
  /** UTC epoch seconds. */
  time: number;
  /** The price that crossed, or the bar's close. */
  price: number;
  /** Indicator alerts: the bar, as /api/bars gives times. */
  bar: string | number | null;
  /** Indicator alerts: bars before it that met the condition too, unchecked (the app was closed). */
  earlier: number;
}

export interface Alerts {
  alerts: Alert[];
  /** Newest first. */
  log: Firing[];
  /** The newest firing's seq (0: none yet). */
  seq: number;
}

const TRIGGERS = ['once', 'every'] as const;

function parseAlert(item: unknown): Alert | null {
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
  const kind = isRecord(rule) ? rule['kind'] : null;
  const how = TRIGGERS.find((t) => t === trigger);
  if (
    typeof id !== 'string' ||
    typeof symbol !== 'string' ||
    typeof title !== 'string' ||
    how === undefined ||
    !isRecord(rule) ||
    (kind !== 'price' && kind !== 'indicator') ||
    typeof active !== 'boolean' ||
    typeof fired !== 'number'
  ) {
    return null;
  }
  // The rule only goes back to the server (an undone delete), which validates it again.
  const body = { symbol, title, trigger: how, rule: rule as AlertBody['rule'] };
  const at = typeof firedAt === 'number' ? firedAt : null;
  return { id, symbol, title, kind, trigger: how, active, fired, firedAt: at, body };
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
    typeof price !== 'number' ||
    typeof earlier !== 'number'
  ) {
    return null;
  }
  const at = typeof bar === 'string' || typeof bar === 'number' ? bar : null;
  return { seq, alertId, symbol, title, time, price, bar: at, earlier };
}

export function parseAlerts(body: unknown): Alerts {
  if (isRecord(body)) {
    const f = fieldsOf<Schemas['Alerts']>(body);
    const [list, log, seq] = [f('alerts'), f('log'), f('seq')];
    if (Array.isArray(list) && Array.isArray(log) && typeof seq === 'number') {
      const alerts = list.map(parseAlert);
      const firings = log.map(parseFiring);
      if (alerts.every((a) => a !== null) && firings.every((x) => x !== null)) {
        return { alerts, log: firings, seq };
      }
    }
  }
  throw new Error('Unexpected /api/alerts response');
}

function parseOne(body: unknown): Alert {
  const alert = parseAlert(body);
  if (alert === null) throw new Error('Unexpected alert');
  return alert;
}

const ALERTS_KEY = ['alerts'];
const ALERTS_POLL_MS = 5_000;

/** The alerts and their log, polled: one query for the panel and the notifications. */
export function useAlerts() {
  return useQuery({
    queryKey: ALERTS_KEY,
    queryFn: ({ signal }) => apiGet('/alerts', parseAlerts, { signal }),
    refetchInterval: ALERTS_POLL_MS,
  });
}

/** Create, pause or resume, delete, clear the log; the list reloads after each. */
export function useAlertActions() {
  const client = useQueryClient();
  const after = <T>(request: Promise<T>) =>
    request.finally(() => void client.invalidateQueries({ queryKey: ALERTS_KEY }));
  const path = (id: string) => `/alerts/${encodeURIComponent(id)}`;
  return {
    create: (body: AlertBody) => after(apiPost('/alerts', body, parseOne)),
    setActive: (id: string, active: boolean) => after(apiPut(path(id), { active }, parseOne)),
    remove: (id: string) => after(apiDelete(path(id))),
    clearLog: () => after(apiDelete('/alerts/log')),
  };
}

/** Each new firing: a toast, and a browser notification while the page is hidden (each firing's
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
    const newest = fresh[0];
    if (newest === undefined) return; // the log was cleared meanwhile
    const more = fresh.length > 1 ? ` (and ${String(fresh.length - 1)} more)` : '';
    useUiStore.getState().showToast(`Alert: ${newest.title}${more}`);
    if (document.hidden && 'Notification' in window && Notification.permission === 'granted') {
      for (const f of fresh) {
        new Notification(`ChartLab alert: ${f.symbol}`, {
          body: f.title,
          tag: `chartlab-alert-${String(f.seq)}`,
        });
      }
    }
  }, [data]);
}
