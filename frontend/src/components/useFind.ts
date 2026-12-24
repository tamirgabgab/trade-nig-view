import { useMemo } from 'react';

import { useAlerts } from '../api/alerts.ts';
import type { Bar } from '../api/bars.ts';
import { checkLine, useExpressionCheck } from '../api/expressions.ts';
import { useOccurrences, type OccurrencesBody } from '../api/occurrences.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { format, plural } from './formatNumber.ts';
import { useDebounced } from './lab/useDebounced.ts';

type Time = Bar['time'];

/** What Find knows of its condition on the active chart. */
export interface Find {
  /** The question asked: the symbol, the bars and the condition. */
  key: string;
  /** The bars it became true on, oldest first; in a replay, up to its bar alone. */
  times: readonly Time[];
  /** The place in `times` of the one the chart was brought to; -1: none. */
  at: number;
  /** The closed bars it was looked for on; null: no answer (yet). */
  bars: number | null;
  /** In a replay: the first one after its bar. For the pause and the jump, never shown. */
  next: Time | undefined;
  /** The answer is on its way, for the text as it stands now. */
  waiting: boolean;
  /** Why it cannot be looked for. */
  problem: string | null;
  /** What is wrong with the text: its field says it there. */
  mistake: string | null;
  /** The watcher open in the Logic analyzer, whose firings can be looked for. */
  watcher: string | null;
  /** They are what is looked for, not the text. */
  own: boolean;
}

const NONE: readonly Time[] = [];

/** How many of `times` (oldest first) are on or before `until`. */
export function countTo(times: readonly Time[], until: Time): number {
  const last = barSeconds(until);
  let [low, high] = [0, times.length];
  while (low < high) {
    const mid = (low + high) >> 1;
    if (barSeconds(times[mid] ?? 0) <= last) low = mid + 1;
    else high = mid;
  }
  return low;
}

/** Where it stands: "17 of 55 · 03/05/2024". A replay says nothing of what comes after its bar. */
export function findText({ waiting, problem, bars, times, at }: Find, replaying: boolean): string {
  if (waiting) return 'Looking…';
  if (problem !== null) return problem;
  if (bars === null) return '';
  const n = format(times.length, 'count');
  if (replaying) {
    if (times.length === 0) return 'None so far';
    return at < 0 ? `${n} so far` : `${format(at + 1, 'count')} of ${n} so far`;
  }
  if (times.length === 0) return `None on ${plural(bars, 'bar')}`;
  return at < 0 ? `${n} found` : `${format(at + 1, 'count')} of ${n}`;
}

/** Find on the active chart (WV1); `active` false: another chart, which asks for nothing. */
export function useFind(active: boolean): Find {
  const on = useFindStore((s) => s.open) && active;
  const typed = useFindStore((s) => s.text);
  const byWatcher = useFindStore((s) => s.watcher);
  const found = useFindStore((s) => s.found);
  const analysed = useLaneStore((s) => (s.target?.kind === 'watcher' ? s.target.alertId : null));
  const series = useChartDataStore((s) => s.data?.series ?? null);
  const cursor = useReplayStore((s) => (s.mode === 'on' ? s.cursor : null));
  const live = useReplayStore((s) => s.mode === 'off');

  const alerts = useAlerts(on && analysed !== null);
  const alert = alerts.data?.alerts.find((a) => a.id === analysed);
  // One that was deleted leaves the text to look for.
  const own = byWatcher && analysed !== null && (alert !== undefined || alerts.isPending);
  const reads = alert?.body.rule.kind === 'watcher' ? alert.body.rule.interval : null;
  const text = useDebounced(typed, 300);
  const interval = useChartStore((s) => s.interval);
  const check = useExpressionCheck(on && !own ? text : '', interval);
  const rule = check.data?.ok === true && check.data.kind === 'bool' ? check.data : null;

  const body = useMemo((): OccurrencesBody | null => {
    if (!on || series === null) return null;
    const { symbol, interval, adjusted, extended, transform } = series;
    if (own)
      return reads === interval ? { symbol, of: { kind: 'watcher', alert_id: analysed } } : null;
    if (rule === null) return null;
    return {
      symbol,
      of: {
        kind: 'expression',
        text: rule.text ?? text, // its saved expressions written out
        calendar: 'auto',
        zone: 'auto',
        interval,
        adjusted,
        extended: extended === true,
        transform,
      },
    };
  }, [on, series, own, reads, analysed, rule, text]);
  const answer = useOccurrences(body, live);

  // No series: the chart is loading another symbol, interval or kind of price.
  const asked = own
    ? on && (alert === undefined || series === null)
    : on && typed.trim() !== '' && (typed !== text || check.isPending || series === null);
  const hours = own && answer.data?.extended === true && series?.extended !== true;
  const problem = !on
    ? null
    : own && reads !== null && series !== null && body === null
      ? `It reads ${reads} bars; this chart shows ${series.interval}`
      : hours
        ? 'It reads the extended hours too; this chart hides them'
        : answer.data === undefined
          ? (answer.error?.message ?? (own ? null : (check.error?.message ?? null)))
          : null;
  const data = body === null || problem !== null ? undefined : answer.data;
  const all = data?.time ?? NONE;
  const n = cursor === null ? all.length : countTo(all, cursor);
  const times = useMemo(() => (n === all.length ? all : all.slice(0, n)), [all, n]);
  const key = useMemo(() => JSON.stringify(body), [body]);
  const said = checkLine(on && !own && text.trim() !== '' ? check.data : undefined, 'bool');
  const place = found !== null && found.key === key ? countTo(times, found.time) - 1 : -1;
  return {
    key,
    times,
    at: found !== null && times[place] === found.time ? place : -1,
    bars: data?.bars ?? null,
    next: cursor === null ? undefined : all[n],
    waiting: problem === null && (asked || (body !== null && answer.isPending)),
    problem,
    mistake: said?.wrong === true ? said.text : null,
    watcher: alert?.title ?? null,
    own,
  };
}
