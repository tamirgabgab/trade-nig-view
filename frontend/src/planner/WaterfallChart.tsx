import { useState, type ReactNode } from 'react';

import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { extent, niceTicks } from '../components/plotScale.ts';
import { INKS, type WaterfallRow } from './plannerCharts.ts';
import styles from './Planner.module.css';
import { useChartWidth } from './useChartWidth.ts';

const TOP = 8;
const AXIS = 24;
const SIDE = 10;
const LABEL = 16;
const BAR = 6;
const AFTER = 8;

/**
 * A way from one value to another, a row a step, all on one axis (TY9; the portfolio's, WV5): a
 * bar a series, from where it stood to where the step leaves it, and a total's from zero to where
 * it stands. The pointer reads a row; a drag zooms the axis.
 */
export function WaterfallChart({
  rows,
  names,
  title,
  label,
  money,
  signedMoney,
  written = false,
  footer,
}: {
  rows: readonly WaterfallRow[];
  /** The series, A first; one: its name is not written beside its amounts. */
  names: readonly string[];
  title: string;
  label: string;
  /** A total's amount and the axis's, and a step's. */
  money: (value: number) => string;
  signedMoney: (value: number) => string;
  /** Each row's amount stands at its end (one series). */
  written?: boolean;
  footer?: ReactNode;
}) {
  const [box, W] = useChartWidth();
  const [hovered, setHovered] = useState<number | null>(null);
  const row = LABEL + names.length * (BAR + 1) + AFTER;
  const H = TOP + rows.length * row + AXIS;
  // Each series' [from, to] a row.
  const bars = names.map((_, o) => {
    let at = 0;
    return rows.map((r): readonly [number, number] => {
      const from = r.total === true ? 0 : at;
      at = from + (r.amounts[o] ?? 0);
      return [from, at];
    });
  });
  const [low, high] = extent([0, ...bars.flat(2)], 0.04);
  const view = usePageChart({
    domain: [low, Math.max(high, low + 1e-9)],
    data: bars.map((b) => String(b.at(-1)?.[1])).join('|'),
    width: W,
    plot: { left: SIDE, right: SIDE, top: TOP, bottom: AXIS },
  });
  const { plot, x: px } = view;
  // The names start after the zero line where they would cross it.
  const zero = px(0);
  const nameAt = zero >= SIDE && zero < W / 3 ? zero + 4 : SIDE;
  const read = rows[hovered ?? rows.length - 1];
  const amount = (r: WaterfallRow, o: number) =>
    (r.total === true ? money : signedMoney)(r.amounts[o] ?? 0);
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title={title}
      label={label}
      width={W}
      height={H}
      plot={plot}
      view={view}
      readout={
        read !== undefined &&
        `${read.label}: ${names
          .map((name, o) => (names.length > 1 ? `${name} ${amount(read, o)}` : amount(read, o)))
          .join(' · ')}`
      }
      axes={
        <>
          {niceTicks(view.from, view.to, Math.max(2, Math.round(W / 170))).map((value) => (
            <g key={value} className={styles.grid}>
              <line x1={px(value)} x2={px(value)} y1={TOP} y2={H - AXIS} />
              <text
                className={styles.axisTick}
                x={px(value)}
                y={H - 7}
                textAnchor={px(value) < 60 ? 'start' : px(value) > W - 60 ? 'end' : 'middle'}
              >
                {money(value)}
              </text>
            </g>
          ))}
          {view.from <= 0 && view.to >= 0 && (
            <line className={styles.zero} x1={px(0)} x2={px(0)} y1={TOP} y2={H - AXIS} />
          )}
          {rows.map((r, k) => (
            <text key={r.label} className={styles.stepName} x={nameAt} y={TOP + k * row + 12}>
              {r.label}
            </text>
          ))}
          {written &&
            rows.map((r, k) => (
              <text
                key={r.label}
                className={styles.stepName}
                x={W - SIDE}
                y={TOP + k * row + 12}
                textAnchor="end"
              >
                {amount(r, 0)}
              </text>
            ))}
        </>
      }
      footer={footer}
    >
      {names.map((name, o) => (
        <g key={name} className={`${styles.marks} ${INKS[o] ?? ''}`}>
          {rows.map((r, k) => {
            const [from, to] = bars[o]?.[k] ?? [0, 0];
            // A step that moves this series nothing has no bar.
            if (from === to) return null;
            return (
              <rect
                key={r.label}
                className={r.tone === undefined ? undefined : styles[r.tone]}
                data-series={name}
                x={Math.min(px(from), px(to))}
                width={Math.max(Math.abs(px(to) - px(from)), 1)}
                y={TOP + k * row + LABEL + o * (BAR + 1)}
                height={BAR}
              />
            );
          })}
        </g>
      ))}
      {rows.map((r, k) => (
        <rect
          key={r.label}
          className={styles.hover}
          x={0}
          width={W}
          y={TOP + k * row}
          height={row}
          onPointerEnter={() => {
            setHovered(k);
          }}
          onPointerLeave={() => {
            setHovered(null);
          }}
        />
      ))}
    </ChartFrame>
  );
}
