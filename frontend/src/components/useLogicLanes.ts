import { useEffect, useMemo, useState, type RefObject } from 'react';

import { useAlerts } from '../api/alerts.ts';
import type { Bar, Interval } from '../api/bars.ts';
import type { SeriesQuery } from '../api/indicators.ts';
import {
  placesOf,
  spanOf,
  useLanes,
  type Lane,
  type LaneMark,
  type Lanes,
  type LanesBody,
} from '../api/lanes.ts';
import type { ChartEngine, IndicatorLine } from '../chart/ChartEngine.ts';
import { LANES_GROUP, type LaneView } from '../chart/laneLayer.ts';
import { useChartStore } from '../store/chartStore.ts';
import {
  colorOf,
  lookOf,
  NO_LOOK,
  useLaneLooks,
  type BusFormat,
  type LaneLook,
} from '../store/laneLooks.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { showInterval } from './openLanes.ts';
import { intervalUse, type IndicatorView } from './useChartIndicators.ts';

/** What the Logic analyzer's legend shows (the canvas draws the waveforms). */
export interface LogicLanes {
  /** The names, colours and buses the user gave its lanes (LK9b), and the rule they are saved by. */
  look: LaneLook;
  rule: string;
  title: string;
  /** What the rule reads: "1D bars, adjusted". */
  reads: string;
  /** Instead of the lanes: why there are none. */
  message: string | null;
  /** The rule's bars are not the chart's: how, and the button that shows them. */
  match: { note: string; label: string; run: () => void } | null;
  lanes: readonly Lane[];
  /** The open lanes after these, and those passed over before them. */
  more: number;
  skip: number;
  /** For each chart bar its place in the lanes' (undefined: the rule has no such bar). */
  places: readonly (number | undefined)[];
  marks: ReadonlyMap<number, LaneMark>;
  /** The marks' key: an expression has no log. */
  key: string;
}

/** The rule asked for: how it is named, the bars it reads and the request (null: no such watcher). */
interface Asked {
  title: string;
  /** Its looks are saved by this (`laneLooks.ts`). */
  rule: string;
  interval: Interval;
  of: LanesBody['of'] | null;
}

const NO_LINES: readonly IndicatorLine[] = [];

/** A bus's value (LK9b): its lanes' states side by side, as hex digits or how many are true; `x`
 *  in place of what is undecided. */
export function busValue(states: string, format: BusFormat): string {
  if (format === 'bits') return states.replaceAll('-', 'x');
  if (format === 'count') {
    const ones = states.replaceAll('0', '').length;
    return `${states.includes('-') ? 'x' : String(ones)}/${String(states.length)}`;
  }
  const whole = states.padStart(Math.ceil(states.length / 4) * 4, '0');
  return (whole.match(/.{4}/g) ?? [])
    .map((four) => (four.includes('-') ? 'x' : parseInt(four, 2).toString(16).toUpperCase()))
    .join('');
}

/** A lane's state on a bar of its own ('' past them): a bus's is its value, a state machine's its
 *  state's number. */
export function stateAt(lane: Lane, at: number, look: LaneLook): string {
  if (lane.bits == null) return lane.states.charAt(at);
  const states = lane.bits.map((bit) => bit.states.charAt(at)).join('');
  return states === '' ? '' : busValue(states, look.buses[-lane.id]?.format ?? 'bits');
}

/** The lanes and the marks lined up with the chart's bars by time. */
export function laneView(
  data: Lanes,
  places: readonly (number | undefined)[],
  skip = 0,
  look = NO_LOOK,
  style: LaneView['style'] = 'wave',
): LaneView {
  const index = new Map(places.map((p, i) => [p, i]));
  const forming = places.findIndex((p) => p !== undefined && p >= data.closed);
  const onChart = (bars: readonly number[]) => bars.flatMap((at) => index.get(at) ?? []);
  return {
    lanes: data.lanes.map((lane) => ({
      cells: places.map((p) => (p === undefined ? ' ' : stateAt(lane, p, look))),
      bus: lane.bits != null || lane.machine != null,
      ...(lane.machine != null && {
        states: { names: lane.machine.names, again: new Set(onChart(lane.machine.again)) },
      }),
      color: colorOf(look, lane),
    })),
    style,
    marks: data.marks.flatMap(({ at, kind }) => {
      const i = index.get(at);
      return i === undefined ? [] : [{ at: i, kind }];
    }),
    forming: forming < 0 ? places.length : forming,
    rows: data.lanes.length + 1 + (data.more + skip > 0 ? 1 : 0),
  };
}

/** What a watcher read, and how the chart's bars differ from it when they do. */
export function barsRead(
  data: Pick<Lanes, 'adjusted' | 'extended'>,
  interval: Interval,
  series: Pick<SeriesQuery, 'adjusted' | 'extended'>,
): { reads: string; note: string | null } {
  const reads = [
    `${interval} bars`,
    data.adjusted ? 'adjusted' : 'not adjusted',
    ...(data.extended ? ['extended hours'] : []),
  ].join(', ');
  const parts = [
    ...(data.adjusted === series.adjusted
      ? []
      : [`the chart is ${series.adjusted ? '' : 'not '}adjusted`]),
    // Its own hours missing on the chart hide its lanes there; the chart's extra bars are blank.
    ...(data.extended && series.extended !== true ? ['the chart hides the extended hours'] : []),
  ];
  return { reads, note: parts.length === 0 ? null : parts.join(', ') };
}

/**
 * The Logic analyzer on a chart (LK9, ADR 0221): the active chart's, when a rule is open. A
 * watcher's rule follows the chart's symbol and reads its own bars; an Expression indicator's reads
 * the chart's. On another interval the lanes give way to a message and a button back. Computed over
 * all the loaded bars (`allBars`) and shown on `bars` (a replay's, up to its cursor). `loaded` is
 * null while another data set loads: the lanes stay on the previous bars, as the indicators do.
 */
export function useLogicLanes(
  active: boolean,
  loaded: SeriesQuery | null,
  allBars: readonly Bar[],
  bars: readonly Bar[],
  views: readonly IndicatorView[],
  live: boolean,
  engineRef: RefObject<ChartEngine | null>,
): { lines: readonly IndicatorLine[]; view: LaneView | null; legend: LogicLanes | null } {
  const [series, setSeries] = useState(loaded);
  if (loaded !== null && loaded !== series) setSeries(loaded);
  const target = useLaneStore((s) => (active ? s.target : null));
  const toggled = useLaneStore((s) => s.toggled);
  const skip = useLaneStore((s) => s.skip);
  const alerts = useAlerts(target?.kind === 'watcher').data;
  const style = useSettingsStore((s) => s.chart.laneStyle);

  const chart = series?.interval ?? null;
  const asked = useMemo((): Asked | null => {
    if (target === null || series === null || chart === null) return null;
    if (target.kind === 'expression') {
      const found = views.find((v) => v.instance.uid === target.uid);
      if (found === undefined) return null; // removed, or on another chart
      const text = (name: string) => String(found.params[name] ?? 'auto');
      const own = found.instance.interval;
      return {
        title: found.label,
        rule: `expression:${text('expression')}`,
        interval:
          own !== undefined && intervalUse(found.spec, own, chart) !== 'chart' ? own : chart,
        of: {
          kind: 'expression',
          text: text('expression'),
          calendar: text('calendar'),
          zone: text('zone'),
          interval: chart,
          adjusted: series.adjusted,
          extended: series.extended === true,
          transform: series.transform,
        },
      };
    }
    if (alerts === undefined) return null;
    const alert = alerts.alerts.find((a) => a.id === target.alertId);
    const body = alert?.body.rule;
    const rule = `watcher:${target.alertId}`;
    return alert === undefined || body?.kind !== 'watcher'
      ? { title: 'Watcher', rule, interval: chart, of: null }
      : {
          title: alert.title,
          rule,
          interval: body.interval,
          of: { kind: 'watcher', alert_id: alert.id },
        };
  }, [target, series, chart, views, alerts]);

  const rule = asked?.rule ?? '';
  const looks = useLaneLooks((s) => s.looks);
  const look = useMemo(() => lookOf(looks, rule), [looks, rule]);
  const symbol = series?.symbol ?? '';
  const fits = asked !== null && asked.interval === chart;
  const body = useMemo((): LanesBody | null => {
    const span = spanOf(allBars);
    return !fits || asked.of === null || span === null
      ? null
      : {
          symbol,
          of: asked.of,
          ...span,
          toggled: [...toggled],
          skip,
          buses: Object.fromEntries(Object.entries(look.buses).map(([n, bus]) => [n, bus.lanes])),
        };
  }, [fits, asked, symbol, allBars, toggled, skip, look.buses]);
  const newest =
    target?.kind === 'watcher'
      ? alerts?.log.find((f) => f.alertId === target.alertId && f.symbol === symbol)?.seq
      : undefined;
  const { data: read, error } = useLanes(body, newest ?? 0, live);
  const data = body === null ? undefined : read;

  const places = useMemo(() => (data === undefined ? [] : placesOf(bars, data.time)), [data, bars]);
  // Lanes on their way keep the pane's height: browsing symbols does not make the chart jump.
  const [rows, setRows] = useState(2);
  const waiting = fits && error === null ? rows : 2;
  const view = useMemo((): LaneView | null => {
    if (asked === null) return null;
    return data === undefined
      ? { lanes: [], style, marks: [], forming: bars.length, rows: waiting }
      : laneView(data, places, skip, look, style);
  }, [asked, data, places, skip, look, style, bars.length, waiting]);
  if (data !== undefined && view !== null && view.rows !== rows) setRows(view.rows);
  useEffect(() => {
    engineRef.current?.setLanes(view);
  }, [engineRef, view]);

  const legend = useMemo((): LogicLanes | null => {
    if (asked === null || series === null) return null;
    const own = asked.of?.kind === 'watcher';
    const other = `It reads ${asked.interval} bars; this chart shows ${series.interval}.`;
    const seen =
      data === undefined
        ? { reads: `${asked.interval} bars`, note: null }
        : barsRead(data, asked.interval, series);
    const show = () => {
      showInterval(asked.interval);
      if (data === undefined) return;
      const store = useChartStore.getState();
      store.setAdjusted(data.adjusted);
      if (data.extended) store.setExtended(true);
    };
    const note = !fits ? '' : own ? seen.note : null;
    return {
      look,
      rule,
      title: asked.title,
      reads: seen.reads,
      message:
        asked.of === null
          ? 'This watcher is not in your alerts.'
          : !fits
            ? other
            : data === undefined
              ? (error?.message ?? 'Loading…')
              : null, // a refresh that failed keeps the lanes
      match:
        note === null
          ? null
          : { note, label: fits ? 'Match its bars' : `Show ${asked.interval} bars`, run: show },
      lanes: data?.lanes ?? [],
      more: data?.more ?? 0,
      skip,
      places,
      marks: new Map(data?.marks.map((m) => [m.at, m])),
      key: !own
        ? '△ became true'
        : `▲ in the log · △ would have fired${data?.lanes[0]?.machine == null ? ' · × did not fire' : ''}`,
    };
  }, [asked, series, fits, data, error, places, skip, look, rule]);

  // An empty line holds the pane the lanes are drawn in.
  const on = asked !== null;
  const lines = useMemo(
    (): readonly IndicatorLine[] =>
      on
        ? [
            {
              key: `${LANES_GROUP}:host`,
              group: LANES_GROUP,
              output: 'host',
              ownPane: true,
              plot: 'line',
              values: bars.map(() => null),
              color: 'transparent',
              lineWidth: 1,
              visible: true,
              style: {},
              displayShift: 0,
              levels: [],
              levelFill: null,
            },
          ]
        : NO_LINES,
    [on, bars],
  );
  return { lines, view, legend };
}
