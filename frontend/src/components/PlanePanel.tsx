import { useState } from 'react';

import { useAlerts, type Alert } from '../api/alerts.ts';
import { usePlane, type Plane, type PlaneBody } from '../api/plane.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import {
  PLANE_PAIRS,
  TRAILS,
  usePlaneStore,
  type PlaneTarget,
  type Trail,
} from '../store/planeStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { ExpressionParam } from './ExpressionParam.tsx';
import forecast from './ForecastPanel.module.css';
import { format, plural } from './formatNumber.ts';
import { barsRead } from './useLogicLanes.ts';
import { OWN_EXPRESSIONS } from './openPlane.ts';
import { PhasePlane } from './PhasePlane.tsx';
import { valueText } from './planeText.ts';
import styles from './PlanePanel.module.css';
import { Skeleton } from './Skeleton.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

const BARS = 250;
const PAIR = 'pair';

const idOf = (t: PlaneTarget) =>
  t.kind === 'pair' ? PAIR : t.kind === 'watcher' ? `watcher:${t.alertId}` : `expression:${t.uid}`;

function targetOf(id: string): PlaneTarget {
  const at = id.indexOf(':');
  if (at < 0) return { kind: 'pair' };
  const rest = id.slice(at + 1);
  return id.startsWith('watcher')
    ? { kind: 'watcher', alertId: rest }
    : { kind: 'expression', uid: rest };
}

/** A watcher whose rule has rows (a Python strategy has none). */
const hasRows = (a: Alert) => a.body.rule.kind === 'watcher' && a.body.rule.strategy == null;

/** What the last bar's plane says in words, under the picture. */
export function PlaneNotes({ plane, decimals }: { plane: Plane; decimals: number }) {
  if (plane.region === null) return null;
  const decided = plane.met.replaceAll('-', '').length;
  const met = plane.met.replaceAll(/[^1]/g, '').length;
  const now = plane.met.at(-1);
  const blocking = plane.held.some((h) => h.blocks);
  const unknown = plane.x.values.at(-1) == null || plane.y.values.at(-1) == null;
  return (
    <div className={forecast.section}>
      <p className={forecast.summary}>
        {now === '1'
          ? 'True on the last bar.'
          : now === '0'
            ? 'Not true on the last bar.'
            : 'Undecided on the last bar.'}{' '}
        True on {format(met, 'count')} of {plural(decided, 'bar')} (filled).
      </p>
      {unknown && (
        <p className={forecast.note}>
          The last bar has no point: one of the numbers is not defined on it yet.
        </p>
      )}
      <p className={forecast.note}>
        {plane.region.length > 0
          ? 'Shaded: where the rule would be true on the last bar. An earlier bar may be true outside it, as its other conditions were not today’s.'
          : plane.held.length === 0
            ? 'Nothing is shaded: no value of these two numbers makes the rule true.'
            : blocking
              ? 'Nothing is shaded: a condition below blocks the rule whatever these two numbers are.'
              : 'Nothing is shaded: the conditions below hold the rule back together.'}
      </p>
      {plane.held.length > 0 && (
        <>
          <h3 className={forecast.heading}>Held as on the last bar</h3>
          <ul className={styles.list} aria-label="Held as on the last bar">
            {plane.held.map((h, i) => (
              <li key={i}>
                <span>{h.met === null ? 'undecided' : h.met ? '✓ true' : '✗ false'}</span>
                <span>{h.label}</span>
                {h.blocks && <strong className={styles.blocks}>blocks</strong>}
              </li>
            ))}
          </ul>
        </>
      )}
      {plane.fixed.length > 0 && (
        <p className={forecast.note}>
          Kept at the last bar’s value:{' '}
          {plane.fixed.map((f) => `${f.label} ${valueText(f, f.value, decimals)}`).join(', ')}.
        </p>
      )}
    </div>
  );
}

/**
 * The Phase plane tab (LK10, ADR 0227): two numbers a rule compares on the chart's symbol, the
 * region where the rule is true, and where the last bars went. The rule is a watcher's (on its own
 * bars), an Expression indicator's or a condition typed over any two numbers (on the chart's). A
 * bar replay ends it at the cursor.
 */
export function PlanePanel() {
  const zone = useDisplayTimeZone();
  const data = useChartDataStore((s) => s.data);
  const series = data?.series ?? null;
  const decimals = data?.decimals ?? 2;
  const { target, axes, pair, trail, show, setAxes, setPair, setTrail } = usePlaneStore();
  const alerts = useAlerts().data;
  const instances = useIndicatorStore((s) => s.instances);
  // A ready pair clears what was typed and not set, too.
  const [started, setStarted] = useState(0);
  const cursor = useReplayStore((s) =>
    s.mode === 'on' && s.symbol === series?.symbol ? s.cursor : null,
  );

  const watchers = alerts?.alerts.filter(hasRows) ?? [];
  const expressions = instances.filter((i) => OWN_EXPRESSIONS.has(i.id));
  const watcher =
    target.kind === 'watcher' ? watchers.find((a) => a.id === target.alertId) : undefined;
  const expression =
    target.kind === 'expression' ? expressions.find((i) => i.uid === target.uid) : undefined;
  const missing =
    target.kind === 'watcher'
      ? alerts !== undefined && watcher === undefined
      : target.kind === 'expression' && expression === undefined;

  const asked = (): PlaneBody | null => {
    if (series === null || missing) return null;
    const bars = {
      interval: series.interval,
      adjusted: series.adjusted,
      extended: series.extended === true,
      transform: series.transform,
    };
    const param = (name: string) => String(expression?.params[name] ?? 'auto');
    const own = expression?.interval ?? series.interval; // its own longer one (LP8)
    if (target.kind === 'watcher' && watcher === undefined) return null; // the alerts are loading
    return {
      symbol: series.symbol,
      of:
        target.kind === 'watcher'
          ? { kind: 'watcher', alert_id: target.alertId }
          : target.kind === 'expression'
            ? {
                kind: 'expression',
                text: param('expression'),
                calendar: param('calendar'),
                zone: param('zone'),
                ...bars,
                interval: own,
                // Extended hours are the chart's bars': longer ones have none.
                extended: bars.extended && own === series.interval,
              }
            : {
                kind: 'pair',
                x: pair.x,
                y: pair.y,
                condition: pair.condition === '' ? null : pair.condition,
                calendar: 'auto',
                zone: 'auto',
                ...bars,
              },
      x: target.kind === 'pair' ? 0 : axes[0],
      y: target.kind === 'pair' ? 1 : axes[1],
      bars: BARS,
      at: cursor === null ? null : { time: barSeconds(cursor), interval: series.interval },
    };
  };
  const body = asked();
  const { data: read, error } = usePlane(body, cursor === null);
  const plane = body === null ? undefined : read;
  const message = missing
    ? target.kind === 'watcher'
      ? 'This watcher is not in your alerts.'
      : 'This expression is not on the chart.'
    : plane === undefined
      ? error?.message
      : undefined; // a refresh that failed keeps the plane

  // An edited rule may have fewer numbers than when these were picked: then its first two, as the
  // server reads it.
  const [x, y] = Math.max(...axes) < (plane?.quantities.length ?? 0) ? axes : ([0, 1] as const);
  const axis = (at: 0 | 1, label: string) => {
    return (
      <label className={forecast.field}>
        {label}
        <select
          value={plane === undefined ? '' : at === 0 ? x : y}
          disabled={plane === undefined}
          onChange={(event) => {
            const k = Number(event.target.value);
            // The number on the other axis already: the two change places.
            setAxes(at === 0 ? [k, k === y ? x : y] : [k === x ? y : x, k]);
          }}
        >
          {plane?.quantities.map((q, i) => (
            <option key={q} value={i}>
              {q}
            </option>
          ))}
        </select>
      </label>
    );
  };

  const interval = series?.interval ?? '1D';
  const texts = target.kind === 'pair' && (
    <div className={forecast.section}>
      {(
        [
          ['x', 'Across', 'any'],
          ['y', 'Up', 'any'],
          ['condition', 'True where (optional)', 'bool'],
        ] as const
      ).map(([key, label, want]) => (
        <div
          key={`${key}-${String(started)}`}
          className={`${forecast.field ?? ''} ${styles.text ?? ''}`}
        >
          <span aria-hidden="true">{label}</span>
          <ExpressionParam
            label={label}
            value={pair[key]}
            interval={interval}
            want={want}
            optional={key === 'condition'}
            onCommit={(text) => {
              setPair({ [key]: text });
            }}
          />
        </div>
      ))}
    </div>
  );
  const preset = PLANE_PAIRS.findIndex(
    (p) => p.x === pair.x && p.y === pair.y && p.condition === pair.condition,
  );
  return (
    <div className={forecast.panel}>
      <div className={`${forecast.settings ?? ''} ${styles.settings ?? ''}`}>
        <label className={`${forecast.field ?? ''} ${styles.wide ?? ''}`}>
          Show
          <select
            value={idOf(target)}
            onChange={(event) => {
              show(targetOf(event.target.value));
            }}
          >
            <option value={PAIR}>Any two numbers</option>
            {watchers.length > 0 && (
              <optgroup label="Watchers">
                {watchers.map((a) => (
                  <option key={a.id} value={`watcher:${a.id}`}>
                    {a.title}
                  </option>
                ))}
              </optgroup>
            )}
            {expressions.length > 0 && (
              <optgroup label="Expressions on the chart">
                {expressions.map((i) => (
                  <option key={i.uid} value={`expression:${i.uid}`}>
                    {String(i.params['expression'] ?? '')}
                  </option>
                ))}
              </optgroup>
            )}
            {missing && <option value={idOf(target)}>Not found</option>}
          </select>
        </label>
        {target.kind === 'pair' ? (
          <label className={forecast.field}>
            Start from
            <select
              value={preset}
              onChange={(event) => {
                const chosen = PLANE_PAIRS[Number(event.target.value)];
                if (chosen === undefined) return;
                setPair({ x: chosen.x, y: chosen.y, condition: chosen.condition });
                setStarted((n) => n + 1);
              }}
            >
              {preset < 0 && <option value={-1}>Your own pair</option>}
              {PLANE_PAIRS.map((p, i) => (
                <option key={p.name} value={i}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <>
            {axis(0, 'Across')}
            {axis(1, 'Up')}
          </>
        )}
        <label className={forecast.field}>
          Trail
          <select
            value={trail}
            onChange={(event) => {
              setTrail(Number(event.target.value) as Trail);
            }}
          >
            {TRAILS.map((n) => (
              <option key={n} value={n}>
                {plural(n, 'bar')}
              </option>
            ))}
          </select>
        </label>
      </div>
      {message !== undefined ? (
        <>
          <p className={forecast.empty} role="alert">
            {message}
          </p>
          {texts}
        </>
      ) : plane === undefined ? (
        <>
          <Skeleton label="Placing the bars…" />
          {texts}
        </>
      ) : (
        <>
          <div className={forecast.section}>
            <PhasePlane
              plane={plane}
              trail={trail}
              decimals={decimals}
              zone={zone}
              title={`${plane.symbol}, ${barsRead(plane, plane.interval, plane).reads}`}
            />
          </div>
          {texts}
          <PlaneNotes plane={plane} decimals={decimals} />
        </>
      )}
    </div>
  );
}
