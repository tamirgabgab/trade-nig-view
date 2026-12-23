import { useAlerts, type Alert } from '../api/alerts.ts';
import type { Interval } from '../api/bars.ts';
import type { Params, SeriesQuery } from '../api/indicators.ts';
import type { LanesBody } from '../api/lanes.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import type { LaneTarget } from '../store/laneStore.ts';

/** The Expression indicators: a true/false one has lanes (LK9), a plane (LK10) and a schematic. */
export const OWN_EXPRESSIONS: ReadonlySet<string> = new Set(['expr', 'expr_price']);

/** A rule's name in a list of them, and back. */
export const idOf = (t: LaneTarget) =>
  t.kind === 'watcher' ? `watcher:${t.alertId}` : `expression:${t.uid}`;

export function targetOf(id: string): LaneTarget {
  const rest = id.slice(id.indexOf(':') + 1);
  return id.startsWith('watcher')
    ? { kind: 'watcher', alertId: rest }
    : { kind: 'expression', uid: rest };
}

/** The bars a chart shows, as an expression's request names them. */
export const barsOf = (series: SeriesQuery) => ({
  interval: series.interval,
  adjusted: series.adjusted,
  extended: series.extended === true,
  transform: series.transform,
});

/** An expression read on `interval` as the chart of `series` reads its own. */
export const expressionOn = (text: string, interval: Interval, series: SeriesQuery) => ({
  ...barsOf(series),
  kind: 'expression' as const,
  text,
  calendar: 'auto',
  zone: 'auto',
  interval,
  // Extended hours are the chart's bars': longer ones have none.
  extended: series.extended === true && interval === series.interval,
});

/** The bars and the clock an expression being edited is read by, where they are not the chart's own. */
export type ExpressionReads = Partial<Omit<ReturnType<typeof expressionOn>, 'kind' | 'text'>>;

/** The calendar and the zone of an Expression indicator, from its parameters. */
export const clockOf = (params: Params) => ({
  calendar: String(params['calendar'] ?? 'auto'),
  zone: String(params['zone'] ?? 'auto'),
});

/** Why a watcher has no lanes, plane or schematic: its rule has no rows (null: it has). */
export const noRows = (strategy: boolean, machine: boolean): string | null =>
  strategy
    ? 'A Python strategy has no rows to show'
    : machine
      ? 'A state machine has states, not rows: the Watch board shows where it is'
      : null;

const hasRows = ({ body: { rule } }: Alert) =>
  rule.kind === 'watcher' && noRows(rule.strategy != null, rule.machine != null) === null;

/** Every rule a panel can show: the watchers and the chart's expressions. */
export function useRules() {
  const alerts = useAlerts().data;
  const instances = useIndicatorStore((s) => s.instances);
  return {
    /** The alerts are in (before that a watcher is not yet missing). */
    loaded: alerts !== undefined,
    watchers: alerts?.alerts.filter(hasRows) ?? [],
    expressions: instances.filter((i) => OWN_EXPRESSIONS.has(i.id)),
  };
}
export type Rules = ReturnType<typeof useRules>;

/** A rule as it is asked for on the chart of `series`, the interval it reads, and why there is none. */
export function readRule(
  target: LaneTarget,
  rules: Rules,
  series: SeriesQuery,
): { of: LanesBody['of'] | null; interval: Interval; missing: string | null } {
  const none = { of: null, interval: series.interval };
  if (target.kind === 'watcher') {
    const rule = rules.watchers.find((a) => a.id === target.alertId)?.body.rule;
    if (rule?.kind !== 'watcher')
      return { ...none, missing: rules.loaded ? 'This watcher is not in your alerts.' : null };
    return {
      of: { kind: 'watcher', alert_id: target.alertId },
      interval: rule.interval,
      missing: null,
    };
  }
  const own = rules.expressions.find((i) => i.uid === target.uid);
  if (own === undefined) return { ...none, missing: 'This expression is not on the chart.' };
  const interval = own.interval ?? series.interval; // its own longer one (LP8)
  return {
    of: {
      ...expressionOn(String(own.params['expression'] ?? ''), interval, series),
      ...clockOf(own.params),
    },
    interval,
    missing: null,
  };
}
