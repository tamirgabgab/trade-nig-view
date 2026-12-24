import { useMemo, useRef, useState } from 'react';

import { useAlertActions, type AlertBody } from '../api/alerts.ts';
import { isSecondInterval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { ALERTABLE, levelAt, type Edge } from '../drawings/alertLine.ts';
import { TOOL_LABELS } from '../drawings/manager.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import type { FollowUpPlan } from '../store/notificationSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import confirm from './ConfirmDialog.module.css';
import panel from './IndicatorSettingsPanel.module.css';
import { flushDrawingSave } from './drawingRemoval.ts';
import { FollowUpFields } from './FollowUpFields.tsx';
import {
  armedText,
  DIRECTIONS,
  movedTitle,
  priceRule,
  priceTitle,
  type Direction,
} from './alertChanges.ts';
import { DateField } from './DateField.tsx';
import { atTick, format } from './formatNumber.ts';
import { ModalShell } from './ModalShell.tsx';
import { NumberInput } from './NumberInput.tsx';
import { symbolName } from './symbolName.ts';
import styles from './SyntheticSymbolDialog.module.css';
import { intervalUse, ruleOutputs, type IndicatorView } from './useChartIndicators.ts';
import type { OverlayAttrs } from './usePresence.ts';
import { Button } from './Button.tsx';

type Op = 'crosses_above' | 'crosses_below' | 'gt' | 'lt';

const OPS: { id: Op; label: string }[] = [
  { id: 'crosses_above', label: 'Crosses above' },
  { id: 'crosses_below', label: 'Crosses below' },
  { id: 'gt', label: 'Greater than' },
  { id: 'lt', label: 'Less than' },
];
type Zoning = 'entering' | 'exiting' | 'entering_or_exiting';
const ZONES: { id: Zoning; label: string }[] = [
  { id: 'entering', label: 'Entering' },
  { id: 'exiting', label: 'Exiting' },
  { id: 'entering_or_exiting', label: 'Entering or exiting' },
];
const PRICE = 'price';
/** LP5: the drawing the dialog was opened on (its line, a channel's edge, a rectangle's zone). */
const DRAWING = 'drawing';
const VALUE = 'value';
/** QB5: a watchlist's stocks breaking their correlation with their sector ETF. */
const BREAK = 'break';
/** The clock's and the plan's kinds (DT7): Watch's options after the indicators. */
const CLOCK = [
  { id: 'time', label: 'Time of day' },
  { id: 'bell', label: 'Opening bell' },
  { id: 'move', label: "% move from yesterday's close" },
  { id: 'orb', label: 'ORB trigger' },
] as const;
type ClockKind = (typeof CLOCK)[number]['id'];
type Trigger = NonNullable<AlertBody['trigger']>;
type MoveWay = 'up' | 'down' | 'either';
/** Before the close starts ticked for a time after 15:00 (an early close keeps its distance). */
const lateInDay = (at: string) => at > '15:00';
const NO_VIEWS: readonly IndicatorView[] = [];

/** An indicator output on the chart: `key` is `uid:output`. */
interface Line {
  key: string;
  label: string;
  view: IndicatorView;
  output: string;
  last: number | null;
}

/** A field's prefilled text (an input's value, not display text). */
const rounded = (x: number | null | undefined, decimals: number) =>
  x === null || x === undefined ? '' : String(atTick(x, decimals));

/**
 * Create an alert (G8) on the chart's symbol: its price crossing a level (checked on every price),
 * or one of its indicators against a value, the close or another indicator (checked at each bar's
 * close on the chart's interval and series). Prefilled with the last close and the indicator's last
 * value. Bars under a minute are the chart's only: there, no indicator alerts. DT7 (ADR 0127): a time
 * of day, the opening bell, a % move from yesterday's close and the ORB trigger, a date, and re-arm
 * (a price alert that rings again once the price is back across the level). LP5 (ADR 0154): opened
 * on a drawing, its line (as the chart draws it, on this chart's interval and scale) or a
 * rectangle's zone, on every price or at each bar's close. FL1 (ADR 0245): on a symbol that is not
 * the chart's (`offChart`), from its `last` price, without the kinds that read the chart. QW3 (ADR
 * 0251): at the level right-clicked on the chart, or on a price alert's own values, to change it.
 */
export function AlertForm({
  attrs,
  offChart = null,
  last = null,
}: {
  attrs: OverlayAttrs | undefined;
  offChart?: string | null;
  last?: number | null;
}) {
  const closeModal = useUiStore((s) => s.closeModal);
  const showToast = useUiStore((s) => s.showToast);
  const charted = useChartStore((s) => s.symbol);
  const symbol = offChart ?? charted;
  const interval = useChartStore((s) => s.interval);
  const data = useChartDataStore((s) => (offChart === null ? s.data : null));
  const display = symbolName(symbol);
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const { create, update } = useAlertActions();
  // The symbol's own tick, not the digits Settings › Numbers shows: the level is saved at it.
  const decimals = info?.decimals ?? data?.decimals ?? 2;
  const views = data?.views ?? NO_VIEWS;
  const seconds = isSecondInterval(interval);
  const lines = useMemo<Line[]>(
    () =>
      views
        // Not one the chart cannot draw (LP8: its interval at or below the chart's).
        .filter((v) => v.spec !== undefined && v.error === null && v.note === null && !seconds)
        .flatMap((view) => {
          const outputs = ruleOutputs(view);
          return outputs.map((o) => ({
            key: `${view.instance.uid}:${o.name}`,
            label: outputs.length > 1 ? `${view.label} · ${o.label}` : view.label,
            view,
            output: o.name,
            last: o.values.at(-1) ?? null,
          }));
        }),
    [views, seconds],
  );
  const close = data?.bars.at(-1)?.close ?? last;
  // A locked scale (a spread at or below zero, LP7) is drawn normal whatever the stored mode.
  const scaleMode = useChartStore((s) => s.scaleMode);
  const scaleLock = useUiStore((s) => s.scaleLock);
  const log = scaleMode === 'log' && scaleLock === null;
  const alertDrawing = useUiStore((s) => s.alertDrawing);
  const picked = useDrawingStore((s) => s.drawings.find((d) => d.id === alertDrawing));
  const alertable = picked !== undefined && ALERTABLE.has(picked.type);
  // Bars under a minute are the chart's only: no drawing alert there (as no indicator alert).
  const drawing = alertable && !seconds ? picked : undefined;
  const zone = drawing?.type === 'rectangle';
  const channel = drawing?.type === 'parallel_channel';
  const [edge, setEdge] = useState<Edge>('upper');
  const [zoning, setZoning] = useState<Zoning>('entering');
  const [atClose, setAtClose] = useState(false);

  const [seed] = useState(() => useUiStore.getState().alertSeed);
  const edited = typeof seed === 'object' ? seed : null;
  const was = edited === null ? null : priceRule(edited);
  const [source, setSource] = useState(drawing === undefined ? PRICE : DRAWING);
  const [direction, setDirection] = useState<Direction>(was?.direction ?? 'crossing');
  // The last price, once there is one, unless a level was given or typed.
  const [given, setLevel] = useState(
    was !== null ? String(was.level) : typeof seed === 'number' ? rounded(seed, decimals) : null,
  );
  if (given === null && close !== null) setLevel(rounded(close, decimals));
  const level = given ?? '';
  const [op, setOp] = useState<Op>('crosses_above');
  const [target, setTarget] = useState(VALUE);
  const [value, setValue] = useState('');
  const [trigger, setTrigger] = useState<Trigger>(edited?.trigger ?? 'once');
  const knobs = useSettingsStore((s) => s.alerts);
  const rearmPct = edited?.body.rearm_pct ?? knobs.rearm_pct;
  const scan = useSettingsStore((s) => s.scan);
  const windowEnd = useSettingsStore((s) => s.check.window_end);
  const [at, setAt] = useState('15:55');
  const [beforeClose, setBeforeClose] = useState(true);
  const [after, setAfter] = useState(String(knobs.bell_after_min));
  const [pct, setPct] = useState(String(knobs.move_pct));
  const [way, setWay] = useState<MoveWay>('either');
  const [orbSide, setOrbSide] = useState<'long' | 'short'>(
    scan.side === 'short' ? 'short' : 'long',
  );
  const [date, setDate] = useState(edited?.date ?? '');
  // NT1: the kind's Telegram channel until this alert's own switch is changed.
  const [telegram, setTelegram] = useState<boolean | null>(edited?.body.telegram ?? null);
  // NT4: none unless given
  const [followUp, setFollowUp] = useState<FollowUpPlan | null>(edited?.body.follow_up ?? null);
  const channels = useSettingsStore((s) => s.notifications.channels);
  const watchlists = useWatchlists().data ?? [];
  const [watchlist, setWatchlist] = useState('');
  // What is wrong, and the field it is about: the error is shown under it ('' for the form, QW2).
  const [error, setError] = useState<{ field: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const firstRef = useRef<HTMLSelectElement>(null);
  const line = lines.find((l) => l.key === source);
  const clock = CLOCK.find((c) => c.id === source)?.id;
  const number = line === undefined ? level : value;
  const breaks = source === BREAK;
  const onDrawing = source === DRAWING && drawing !== undefined;
  const alertKind =
    clock ?? (onDrawing ? 'drawing' : breaks ? 'break' : line ? 'indicator' : 'price');
  const followed = alertKind === 'price' || alertKind === 'indicator'; // NT4's shadow trades
  const lineNow = useMemo(() => {
    if (drawing === undefined || data === null) return null;
    const times = data.bars.map((b) => barSeconds(b.time));
    return levelAt(drawing, times, times.length - 1, log, channel ? edge : null);
  }, [drawing, data, log, channel, edge]);
  const list = watchlist || (watchlists[0]?.name ?? '');

  const onClose = () => {
    closeModal('alert');
  };

  const invalid = (text: string) =>
    text.trim() === '' || !Number.isFinite(Number(text))
      ? 'Enter a number.'
      : line === undefined && Number(text) <= 0
        ? 'Enter a price above 0.'
        : null;

  const dated = date === '' ? {} : { date };
  const clockBody = (kind: ClockKind): AlertBody => {
    const base = { symbol, trigger: kind === 'orb' ? 'once' : trigger, active: true, ...dated };
    switch (kind) {
      case 'time':
        return {
          ...base,
          title: `${display} at ${at}${beforeClose ? ' (before the close)' : ''}`,
          rule: { kind, at, before_close: beforeClose },
        };
      case 'bell':
        return {
          ...base,
          title: `${display} opening bell${after === '0' ? '' : ` +${after} min`}`,
          rule: { kind, after_min: Number(after) },
        };
      case 'move':
        return {
          ...base,
          title: `${display} ${way === 'either' ? '±' : way === 'up' ? '+' : '−'}${pct}% from yesterday's close`,
          rule: { kind, pct: Number(pct), direction: way },
        };
      case 'orb':
        return {
          ...base,
          title: `${display} ORB ${orbSide} trigger (${format(scan.minutes, 'count')} min)`,
          rule: {
            kind,
            side: orbSide,
            minutes: scan.minutes,
            volume_x: scan.volume_x ?? null,
            window_end: windowEnd,
          },
        };
    }
  };

  const body = (): AlertBody => {
    if (clock !== undefined) return clockBody(clock);
    if (onDrawing) {
      const name = `${TOOL_LABELS[drawing.type]}${channel ? ` (${edge} edge)` : ''}`;
      const how = (
        zone ? ZONES.find((z) => z.id === zoning) : DIRECTIONS.find((d) => d.id === direction)
      )?.label;
      return {
        symbol,
        title: `${name}, ${display} ${interval}: ${(how ?? '').toLowerCase()}${atClose ? ' at bar close' : ''}`,
        trigger,
        active: true,
        ...dated,
        ...(trigger === 'rearm' && { rearm_pct: knobs.rearm_pct }),
        rule: {
          kind: 'drawing',
          drawing_id: drawing.id,
          ...(channel && { edge }),
          direction: zone ? zoning : direction,
          interval,
          extended: data?.series?.extended ?? false,
          log,
          close: atClose,
        },
      };
    }
    if (breaks) {
      return {
        symbol: '*',
        title: `Correlation break in ${list}`,
        trigger,
        active: true,
        rule: { kind: 'break', watchlist: list },
      };
    }
    if (line === undefined) {
      return {
        symbol,
        title:
          edited !== null && was !== null && was.direction === direction
            ? movedTitle(edited, was, Number(level))
            : priceTitle(symbol, direction, level),
        trigger,
        active: true,
        ...dated,
        ...(trigger === 'rearm' && { rearm_pct: rearmPct }),
        rule: { kind: 'price', direction, level: Number(level) },
      };
    }
    // The condition's indicators, each once, in the order the operands name them.
    const used: Line[] = [];
    const operand = (l: Line) => {
      let i = used.findIndex((u) => u.view.instance.uid === l.view.instance.uid);
      if (i < 0) i = used.push(l) - 1;
      return { indicator: i, output: l.output, ago: 0 };
    };
    const left = operand(line);
    const other = lines.find((l) => l.key === target);
    const right =
      target === PRICE
        ? { price: 'close' as const, ago: 0 }
        : other !== undefined
          ? operand(other)
          : { value: Number(value), ago: 0 };
    const rightLabel = target === PRICE ? 'close' : (other?.label ?? value);
    const opLabel = OPS.find((o) => o.id === op)?.label.toLowerCase() ?? op;
    return {
      symbol,
      title: `${display} ${interval}: ${line.label} ${opLabel} ${rightLabel}`,
      trigger,
      active: true,
      ...dated,
      rule: {
        kind: 'indicator',
        interval,
        // The chart's series: the server computes on the bars the chart shows.
        adjusted: data?.series?.adjusted ?? true,
        transform: data?.series?.transform ?? 'none',
        extended: data?.series?.extended ?? false,
        // Each with its own interval when longer than the chart's (LP8): the alert reads what
        // the chart draws.
        indicators: used.map((u) => {
          const own = u.view.instance.interval;
          const higher = own !== undefined && intervalUse(u.view.spec, own, interval) === 'higher';
          return {
            id: u.view.instance.id,
            params: u.view.params,
            ...(higher && { interval: own }),
          };
        }),
        condition: { left, op, right },
      },
    };
  };

  const submit = async () => {
    const needsNumber =
      clock === undefined &&
      !breaks &&
      !onDrawing &&
      (line === undefined || (target !== PRICE && !lines.some((l) => l.key === target)));
    const field = needsNumber
      ? line === undefined
        ? 'alert-level'
        : 'alert-value'
      : clock === 'move'
        ? 'alert-pct'
        : clock === 'bell'
          ? 'alert-after'
          : '';
    const problem = needsNumber
      ? invalid(number)
      : clock === 'move' && !(Number(pct) > 0 && Number(pct) <= 100)
        ? 'Enter a move between 0 and 100%.'
        : clock === 'bell' && !(Number.isInteger(Number(after)) && Number(after) >= 0)
          ? 'Enter whole minutes after the open.'
          : breaks && list === ''
            ? 'Save a watchlist first: a break alert watches one (Watchlists panel).'
            : null;
    if (problem !== null) {
      setError({ field, text: problem });
      document.getElementById(field)?.focus();
      return;
    }
    setBusy(true);
    const alert = {
      ...body(),
      ...(telegram !== null && { telegram }),
      ...(followed && followUp !== null && { follow_up: followUp }),
    };
    try {
      if (onDrawing) await flushDrawingSave(); // the server reads the drawing as saved
      const made = await (edited === null ? create(alert) : update(edited.id, alert));
      onClose();
      showToast(armedText(edited === null ? 'Created' : 'Changed', alert.title, made.note));
    } catch (e) {
      setError({ field: '', text: errorText(e) });
      setBusy(false);
    }
  };

  const problemText = error !== null && (
    <p id="alert-error" className={styles.error} role="alert">
      {error.text}
    </p>
  );
  const numberField = (id: string, label: string, text: string, set: (t: string) => void) => (
    <div className={styles.field}>
      <div className={styles.name}>
        <label htmlFor={id}>{label}</label>
        {error?.field === id && problemText}
      </div>
      <NumberInput
        id={id}
        className={panel.control}
        value={text}
        step="any"
        aria-invalid={error?.field === id || undefined}
        aria-describedby={error?.field === id ? 'alert-error' : undefined}
        onChange={(event) => {
          set(event.target.value);
          setError(null);
        }}
        onBlur={() => {
          const problem = invalid(text);
          setError(problem === null ? null : { field: id, text: problem });
        }}
      />
    </div>
  );

  return (
    <ModalShell
      title={`${edited === null ? 'Create' : 'Edit'} alert on ${display}`}
      attrs={attrs}
      guide="guide-chart#alerts"
      initialFocus={firstRef}
      onClose={onClose}
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        {/* A price alert is changed as one (the server refuses another kind). */}
        {edited === null && (
          <div className={styles.field}>
            <label htmlFor="alert-source">Watch</label>
            <select
              id="alert-source"
              ref={firstRef}
              className={panel.control}
              value={source}
              onChange={(event) => {
                const next = lines.find((l) => l.key === event.target.value);
                setSource(event.target.value);
                if (event.target.value === BREAK)
                  setTrigger('every'); // each stock rings once
                else if (
                  event.target.value !== PRICE &&
                  event.target.value !== DRAWING &&
                  trigger === 'rearm'
                )
                  setTrigger('once'); // price and lines only
                if (next !== undefined) setValue(rounded(next.last, decimals));
                setError(null);
              }}
            >
              {drawing !== undefined && (
                <option value={DRAWING}>{TOOL_LABELS[drawing.type]}</option>
              )}
              <option value={PRICE}>Price</option>
              {lines.map((l) => (
                <option key={l.key} value={l.key}>
                  {l.label}
                </option>
              ))}
              {CLOCK.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
              <option value={BREAK}>Correlation break in a watchlist</option>
            </select>
          </div>
        )}
        {onDrawing ? (
          <>
            {channel && (
              <div className={styles.field}>
                <label htmlFor="alert-edge">Edge</label>
                <select
                  id="alert-edge"
                  className={panel.control}
                  value={edge}
                  onChange={(event) => {
                    setEdge(event.target.value === 'lower' ? 'lower' : 'upper');
                  }}
                >
                  <option value="upper">Upper edge</option>
                  <option value="lower">Lower edge</option>
                </select>
              </div>
            )}
            <div className={styles.field}>
              <label htmlFor="alert-drawing-condition">Condition</label>
              <select
                id="alert-drawing-condition"
                className={panel.control}
                value={zone ? zoning : direction}
                onChange={(event) => {
                  const v = event.target.value;
                  if (zone) setZoning(ZONES.find((z) => z.id === v)?.id ?? 'entering');
                  else setDirection(DIRECTIONS.find((d) => d.id === v)?.id ?? 'crossing');
                }}
              >
                {(zone ? ZONES : DIRECTIONS).map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={atClose}
                onChange={(event) => {
                  setAtClose(event.target.checked);
                }}
              />
              At bar close ({interval})
            </label>
          </>
        ) : breaks ? (
          <div className={styles.field}>
            <label htmlFor="alert-watchlist">Watchlist</label>
            <select
              id="alert-watchlist"
              className={panel.control}
              value={list}
              onChange={(event) => {
                setWatchlist(event.target.value);
              }}
            >
              {watchlists.map((w) => (
                <option key={w.name} value={w.name}>
                  {w.name}
                </option>
              ))}
            </select>
          </div>
        ) : clock === 'time' ? (
          <>
            <div className={styles.field}>
              <label htmlFor="alert-at">At (exchange clock)</label>
              <input
                id="alert-at"
                type="time"
                className={panel.control}
                value={at}
                required
                onChange={(event) => {
                  setAt(event.target.value);
                  setBeforeClose(lateInDay(event.target.value));
                }}
              />
            </div>
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={beforeClose}
                onChange={(event) => {
                  setBeforeClose(event.target.checked);
                }}
              />
              Before the close (an early close keeps the distance)
            </label>
          </>
        ) : clock === 'bell' ? (
          numberField('alert-after', 'Minutes after the open', after, setAfter)
        ) : clock === 'move' ? (
          <>
            <div className={styles.field}>
              <label htmlFor="alert-way">Direction</label>
              <select
                id="alert-way"
                className={panel.control}
                value={way}
                onChange={(event) => {
                  const v = event.target.value;
                  setWay(v === 'up' || v === 'down' ? v : 'either');
                }}
              >
                <option value="either">Either way</option>
                <option value="up">Up</option>
                <option value="down">Down</option>
              </select>
            </div>
            {numberField('alert-pct', 'Move %', pct, setPct)}
          </>
        ) : clock === 'orb' ? (
          <div className={styles.field}>
            <label htmlFor="alert-orb-side">Side</label>
            <select
              id="alert-orb-side"
              className={panel.control}
              value={orbSide}
              onChange={(event) => {
                setOrbSide(event.target.value === 'short' ? 'short' : 'long');
              }}
            >
              <option value="long">Long: a close above the range</option>
              <option value="short">Short: a close below the range</option>
            </select>
          </div>
        ) : line === undefined ? (
          <>
            <div className={styles.field}>
              <label htmlFor="alert-direction">Condition</label>
              <select
                id="alert-direction"
                ref={edited === null ? undefined : firstRef}
                className={panel.control}
                value={direction}
                onChange={(event) => {
                  setDirection(
                    DIRECTIONS.find((d) => d.id === event.target.value)?.id ?? 'crossing',
                  );
                }}
              >
                {DIRECTIONS.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>
            {numberField('alert-level', 'Level', level, setLevel)}
          </>
        ) : (
          <>
            <div className={styles.field}>
              <label htmlFor="alert-op">Condition</label>
              <select
                id="alert-op"
                className={panel.control}
                value={op}
                onChange={(event) => {
                  setOp(OPS.find((o) => o.id === event.target.value)?.id ?? 'crosses_above');
                }}
              >
                {OPS.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <div className={styles.field}>
              <label htmlFor="alert-target">Against</label>
              <select
                id="alert-target"
                className={panel.control}
                value={target}
                onChange={(event) => {
                  setTarget(event.target.value);
                  setError(null);
                }}
              >
                <option value={VALUE}>Value</option>
                <option value={PRICE}>Close</option>
                {lines
                  .filter((l) => l.key !== source)
                  .map((l) => (
                    <option key={l.key} value={l.key}>
                      {l.label}
                    </option>
                  ))}
              </select>
            </div>
            {target === VALUE && numberField('alert-value', 'Value', value, setValue)}
          </>
        )}
        {clock !== 'orb' && (
          <div className={styles.field}>
            <label htmlFor="alert-trigger">Trigger</label>
            <select
              id="alert-trigger"
              className={panel.control}
              value={trigger}
              onChange={(event) => {
                const v = event.target.value;
                setTrigger(v === 'every' || v === 'rearm' ? v : 'once');
              }}
            >
              <option value="once">Only once</option>
              <option value="every">
                {breaks ? 'Every break' : clock === undefined ? 'Every time' : 'Every day'}
              </option>
              {(source === PRICE || (onDrawing && !zone)) && (
                <option value="rearm">Re-arm when the price is back</option>
              )}
            </select>
          </div>
        )}
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={telegram ?? channels[alertKind].telegram}
            onChange={(event) => {
              setTelegram(event.target.checked);
            }}
          />
          Send to Telegram
        </label>
        {followed && <FollowUpFields value={followUp} onChange={setFollowUp} />}
        {clock !== 'orb' && !breaks && (
          <div className={styles.field}>
            <label htmlFor="alert-date">Only on (exchange date, optional)</label>
            <DateField
              id="alert-date"
              label="Only on (exchange date, optional)"
              className={panel.control}
              value={date}
              onChange={setDate}
              optional
            />
          </div>
        )}
        <p className={styles.hint}>
          {onDrawing
            ? `${
                lineNow === null
                  ? 'Outside the drawing’s span on the last bar.'
                  : Array.isArray(lineNow)
                    ? `Between ${format(lineNow[0], 'price', { decimals })} and ${format(lineNow[1], 'price', { decimals })} on the last bar.`
                    : `The line is at ${format(lineNow, 'price', { decimals })} on the last bar.`
              } ${
                atClose
                  ? `Checked when each ${interval} bar closes, on its close.`
                  : 'Checked on every price while ChartLab runs.'
              } It follows the drawing: moving it moves the level.`
            : breaks
              ? 'Rings when a stock of the watchlist newly breaks its correlation with its sector ETF in the relationships lab’s run (Sectors › Relations, after each close): below its own range, past the family’s FDR over the watchlist’s stocks. Each stock rings once until a run finds it back inside.'
              : clock === 'time'
                ? 'Rings on trading days at this time on the exchange’s clock (UTC for a coin). Without Before the close, a time after an early close rings at the close.'
                : clock === 'bell'
                  ? 'Rings at the NYSE session’s open, plus these minutes. US stocks and ETFs.'
                  : clock === 'move'
                    ? 'Rings once a day when the price is this far from the last daily close before today.'
                    : clock === 'orb'
                      ? `Once, on today’s session (the next one once it has closed): rings when a 5m bar closes beyond the first ${format(scan.minutes, 'count')} minutes’ range inside the entry window (to ${windowEnd}). Matched a rule, not advice.`
                      : line === undefined
                        ? `Checked on every price while ChartLab runs${trigger === 'every' ? ', at most once a minute' : trigger === 'rearm' ? `, again once the price is back ${format(rearmPct, 'percent')} across the level` : ''}.${seconds && views.length > 0 ? ' Indicator alerts need a chart of 1m or longer.' : ''}${seconds && alertable ? ' A drawing alert needs a chart of 1m or longer.' : ''}`
                        : `Checked when each ${interval} bar closes, while ChartLab runs; closed bars are checked when it starts again.`}
        </p>
        {error?.field === '' && problemText}
        <div className={confirm.actions}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={busy}>
            {edited === null ? 'Create alert' : 'Save alert'}
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
