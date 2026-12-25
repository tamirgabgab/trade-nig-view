import type { QueryClient } from '@tanstack/react-query';

import { alertActions, type Alert, type AlertBody } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { followWatcher } from '../store/laneLooks.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { symbolName } from './symbolName.ts';

/**
 * What the chart's lines (QW3, ADR 0251), the Create alert form and the Alerts tab do to an alert:
 * its words, and its changes, each with Undo in the toast.
 */
export type PriceRule = Extract<AlertBody['rule'], { kind: 'price' }>;
export type Direction = NonNullable<PriceRule['direction']>;

export const DIRECTIONS: { id: Direction; label: string }[] = [
  { id: 'crossing', label: 'Crossing' },
  { id: 'crossing_up', label: 'Crossing up' },
  { id: 'crossing_down', label: 'Crossing down' },
];

/** An indicator alert's comparisons. */
export type Op = 'crosses_above' | 'crosses_below' | 'gt' | 'lt';

export const OPS: { id: Op; label: string }[] = [
  { id: 'crosses_above', label: 'Crosses above' },
  { id: 'crosses_below', label: 'Crosses below' },
  { id: 'gt', label: 'Greater than' },
  { id: 'lt', label: 'Less than' },
];

/** Which way a move from yesterday's close rings. */
export type MoveWay = 'up' | 'down' | 'either';

/** A move alert in words: "AAPL ±3% from yesterday's close". */
export const moveTitle = (symbol: string, way: MoveWay, pct: string): string =>
  `${symbolName(symbol)} ${way === 'either' ? '±' : way === 'up' ? '+' : '−'}${pct}% from yesterday's close`;

/** The price rule of `alert`, or null (another kind has no level). */
export const priceRule = (alert: Alert): PriceRule | null =>
  alert.body.rule.kind === 'price' ? alert.body.rule : null;

/** A price alert in words: "AAPL crossing up 200". */
export function priceTitle(symbol: string, direction: Direction, level: string): string {
  const how = DIRECTIONS.find((d) => d.id === direction)?.label ?? '';
  return `${symbolName(symbol)} ${how.toLowerCase()} ${level}`;
}

/** `alert`'s words at `level`: its own (a chat's "NVDA breakout over 180") with the new number, or,
 *  when it moved and they do not name the old one, the app's. */
export function movedTitle(alert: Alert, rule: PriceRule, level: number): string {
  if (level === rule.level) return alert.title;
  const named = [...alert.title.matchAll(/\d[\d,]*(?:\.\d+)?/g)].findLast(
    ([n]) => Number(n.replaceAll(',', '')) === rule.level,
  );
  return named === undefined
    ? priceTitle(alert.symbol, rule.direction, String(level))
    : `${alert.title.slice(0, named.index)}${String(level)}${alert.title.slice(named.index + named[0].length)}`;
}

const failed = (e: unknown) => {
  useUiStore.getState().showError(`The alert could not be changed: ${errorText(e)}`);
};

/** The toast's words for an alert as armed: why it is silent today, if it is. */
export const armedText = (done: string, title: string, note: string | null) =>
  `${done} alert: ${title}${note === null ? '' : `. ${note}`}`;

/** Save `alert` at `level` (its line was dragged there). */
export function moveAlert(client: QueryClient, alert: Alert, level: number): void {
  const rule = priceRule(alert);
  if (rule === null) return;
  const { update } = alertActions(client);
  const title = movedTitle(alert, rule, level);
  update(alert.id, { ...alert.body, title, rule: { ...rule, level } })
    .then((made) => {
      useUiStore.getState().showToast(armedText('Moved', title, made.note), () => {
        update(alert.id, alert.body).catch(failed);
      });
    })
    .catch(failed);
}

/** Pause `alert`: its line goes with it, so the toast says so and brings it back. */
export function pauseAlert(client: QueryClient, alert: Alert): void {
  const { setActive } = alertActions(client);
  setActive(alert.id, false)
    .then(() => {
      useUiStore.getState().showToast(`Paused alert: ${alert.title}`, () => {
        setActive(alert.id, true).catch(failed);
      });
    })
    .catch(failed);
}

/** Delete `alert`, asking first where Settings says so. */
export function deleteAlert(client: QueryClient, alert: Alert): void {
  const { create, remove } = alertActions(client);
  askFirst({
    title: `Delete the alert “${alert.title}”?`,
    message: 'Undo in the next message puts it back.',
    confirmLabel: 'Delete alert',
    run: () => {
      remove(alert.id)
        .then(() => {
          useUiStore.getState().showToast(`Deleted alert: ${alert.title}`, () => {
            create(alert.body)
              .then((made) => {
                followWatcher(alert.id, made.id);
              })
              .catch(failed);
          });
        })
        .catch(failed);
    },
  });
}
