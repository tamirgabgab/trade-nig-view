import { useState } from 'react';

import type { Plane, PlaneAxis } from '../api/plane.ts';
import type { Trail } from '../store/planeStore.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { formatBarTime } from './formatClock.ts';
import { format } from './formatNumber.ts';
import { ChartFrame } from './pageChart/ChartFrame.tsx';
import styles from './PhasePlane.module.css';
import { STATE_WORDS, valueText } from './planeText.ts';
import { axisRoom, niceTicks, scale } from './plotScale.ts';
import { symbolName } from './symbolName.ts';

const TOP = 22;
const BOTTOM = 36;
const RIGHT = 12;
/** The SVG's text (tokens.css, --text-caption). */
const FONT = 11;
/** The readout names the numbers from this width, px. */
const NAMED = 480;
/** The pointer reads the nearest bar within this many px. */
const REACH = 40;

/** `label` cut to what `room` px hold (the panel's fields say it whole). */
function fitted(label: string, room: number): string {
  const most = Math.max(Math.floor(room / (0.62 * FONT)), 4);
  return label.length <= most ? label : `${label.slice(0, most - 1)}…`;
}

/** The thresholds whose value has room beside the one before it. */
function spaced(lines: readonly number[], at: (v: number) => number, room: number): number[] {
  const kept: number[] = [];
  for (const v of lines) {
    const last = kept.at(-1);
    if (last === undefined || Math.abs(at(v) - at(last)) >= room) kept.push(v);
  }
  return kept;
}

/**
 * The phase plane (LK10, ADR 0227): each bar where its two numbers put it, a ring that is filled
 * where the rule was true and broken where it was undecided; the last `trail` bars joined by a line
 * that fades backwards to the last one; the region where the rule would be true now, and its
 * thresholds. The bar nearest to the pointer (else the last one) is read out above the plot.
 */
export function PhasePlane({
  plane,
  trail,
  decimals,
  zone,
  title,
}: {
  plane: Plane;
  trail: Trail;
  decimals: number;
  zone: string;
  /** The symbol and the bars read, over the plot. */
  title: string;
}) {
  const [ref, width] = useChartWidth();
  const [hovered, setHovered] = useState<number | null>(null);
  const { x: ax, y: ay } = plane;
  const last = plane.time.length - 1;
  const text = (axis: PlaneAxis, value: number | null) => valueText(axis, value, decimals);

  const ups = niceTicks(ay.lo, ay.hi, 5);
  const left = Math.min(
    axisRoom(
      ups.map((v) => text(ay, v)),
      FONT,
    ),
    width / 3,
  );
  const right = width - RIGHT;
  // Nearly square, and never taller than the panel has room for.
  const bottom = TOP + Math.min(Math.max(right - left, 180), 460);
  const x = scale([ax.lo, ax.hi], [left, right]);
  const y = scale([ay.lo, ay.hi], [bottom, TOP]);
  const acrossRoom = axisRoom([text(ax, ax.lo), text(ax, ax.hi)], FONT) + 8;
  const across = niceTicks(ax.lo, ax.hi, Math.max(Math.min((right - left) / acrossRoom, 6), 1));

  const spots = plane.time.map((_, i) => {
    const [vx, vy] = [ax.values[i] ?? null, ay.values[i] ?? null];
    return vx === null || vy === null ? null : { i, px: x(vx), py: y(vy) };
  });
  const shown = spots.filter((s) => s !== null);
  const head = spots[last] ?? null;
  const state = (i: number) => plane.met.charAt(i);
  const pointOf: Readonly<Record<string, string | undefined>> =
    plane.region === null ? {} : { 1: styles.true, '-': styles.undecided };
  const nearest = (px: number, py: number) => {
    let best: { i: number; far: number } | null = null;
    for (const s of shown) {
      const far = Math.hypot(s.px - px, s.py - py);
      if (far <= REACH && (best === null || far <= best.far)) best = { i: s.i, far };
    }
    return best?.i ?? null;
  };
  // Another answer may have fewer bars than the one that was pointed at.
  const read = hovered !== null && hovered <= last ? hovered : last;
  const lit = read === last ? null : (spots[read] ?? null);
  const said = plane.region === null ? undefined : STATE_WORDS[state(read)];
  const [xText, yText] = [text(ax, ax.values[read] ?? null), text(ay, ay.values[read] ?? null)];
  // A narrow panel has no room for the numbers' names: the axes' arrows stand for them.
  const values =
    width < NAMED ? `→ ${xText} · ↑ ${yText}` : `${ax.label} ${xText} · ${ay.label} ${yText}`;
  const readout = `${formatBarTime(plane.time[read] ?? 0, zone)} · ${values}${said === undefined ? '' : ` · ${said}`}`;

  return (
    <ChartFrame
      figure={ref}
      className={styles.figure}
      title="Phase plane"
      label={`${ax.label} across, ${ay.label} up: the last ${format(shown.length, 'count')} bars of ${symbolName(plane.symbol)}`}
      width={width}
      height={bottom + BOTTOM}
      plot={{ left, right: RIGHT, top: TOP, bottom: BOTTOM }}
      view={null}
      readout={readout}
      controls={<h3 className={styles.title}>{title}</h3>}
      axes={
        <>
          {ups.map((v) => (
            <g key={v}>
              <line className={styles.grid} x1={left} x2={right} y1={y(v)} y2={y(v)} />
              <text className={styles.tick} x={left - 4} y={y(v) + 4} textAnchor="end">
                {text(ay, v)}
              </text>
            </g>
          ))}
          {across.map((v) => (
            <g key={v}>
              <line className={styles.grid} x1={x(v)} x2={x(v)} y1={TOP} y2={bottom} />
              <text className={styles.tick} x={x(v)} y={bottom + 14} textAnchor="middle">
                {text(ax, v)}
              </text>
            </g>
          ))}
          <text className={styles.name} x={left} y={TOP - 8}>
            {`↑ ${fitted(ay.label, right - left - 20)}`}
          </text>
          <text className={styles.name} x={right} y={bottom + 30} textAnchor="end">
            {`${fitted(ax.label, right - left - 20)} →`}
          </text>
          <rect
            className={styles.frame}
            x={left}
            y={TOP}
            width={right - left}
            height={bottom - TOP}
          />
        </>
      }
    >
      <g data-region="">
        {(plane.region ?? []).map(([x0, x1, y0, y1]) => (
          <rect
            key={[x0, y0].join()}
            className={styles.region}
            x={x(x0)}
            y={y(y1)}
            width={x(x1) - x(x0)}
            height={y(y0) - y(y1)}
          />
        ))}
      </g>
      {ax.lines.map((v) => (
        <line key={v} className={styles.line} x1={x(v)} x2={x(v)} y1={TOP} y2={bottom} />
      ))}
      {ay.lines.map((v) => (
        <line key={v} className={styles.line} x1={left} x2={right} y1={y(v)} y2={y(v)} />
      ))}
      {spaced(ax.lines, x, acrossRoom).map((v) => (
        <text key={v} className={styles.edge} x={x(v) + 4} y={bottom - 6}>
          {text(ax, v)}
        </text>
      ))}
      {spaced(ay.lines, y, FONT + 3).map((v) => (
        <text key={v} className={styles.edge} x={right - 4} y={y(v) - 4} textAnchor="end">
          {text(ay, v)}
        </text>
      ))}
      <g data-points="">
        {shown.map((s) => (
          <circle
            key={s.i}
            className={`${styles.point ?? ''} ${pointOf[state(s.i)] ?? ''}`}
            cx={s.px}
            cy={s.py}
            r={state(s.i) === '1' ? 3.5 : 2.5}
          />
        ))}
      </g>
      <g data-trail="">
        {spots.slice(Math.max(last - trail, 0)).map((s, k, steps) => {
          const from = steps[k - 1];
          return s === null || from == null ? null : (
            <line
              key={s.i}
              className={styles.trail}
              style={{ opacity: 0.1 + (0.9 * k) / (steps.length - 1) }}
              x1={from.px}
              y1={from.py}
              x2={s.px}
              y2={s.py}
            />
          );
        })}
      </g>
      {head !== null && (
        <circle
          data-last=""
          className={`${styles.last ?? ''} ${state(last) === '1' ? styles.lastTrue : ''}`}
          cx={head.px}
          cy={head.py}
          r={6}
        />
      )}
      {lit !== null && (
        <circle className={styles.lit} data-png="skip" cx={lit.px} cy={lit.py} r={7} />
      )}
      <rect
        className={styles.pointer}
        data-pointer=""
        data-png="skip"
        x={left}
        y={TOP}
        width={Math.max(right - left, 0)}
        height={bottom - TOP}
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          setHovered(nearest(left + event.clientX - box.left, TOP + event.clientY - box.top));
        }}
        onPointerLeave={() => {
          setHovered(null);
        }}
      />
    </ChartFrame>
  );
}
