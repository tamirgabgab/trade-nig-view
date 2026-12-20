import { useState } from 'react';

import type { WaterfallStep } from '../api/planner.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { extent, niceTicks } from '../components/plotScale.ts';
import {
  INKS,
  KEYS,
  waterfallRows,
  type Detail,
  type Values,
  type WaterfallRow,
} from './plannerCharts.ts';
import styles from './Planner.module.css';
import { shekels, signedShekels } from './plannerFormat.ts';
import { PlannerSelect } from './PlannerSelect.tsx';
import { useChartWidth } from './useChartWidth.ts';

const DETAILS: readonly (readonly [Detail, string])[] = [
  ['detailed', 'Detailed'],
  ['grouped', 'Grouped'],
];
const TOP = 8;
const AXIS = 24;
const SIDE = 10;
const LABEL = 16;
const BAR = 6;
const AFTER = 8;

/**
 * Every option's way from the money put in to its end value (TY9), all on one axis: a row a step
 * (or a group of steps), a bar an option from where it stood to where the step leaves it, and the
 * end value last. The steps add up exactly to it; the pointer reads a row; a drag zooms the axis.
 */
export function PlannerWaterfall({
  steps,
  names,
  values,
}: {
  steps: readonly WaterfallStep[];
  names: readonly string[];
  values: Values;
}) {
  const [box, W] = useChartWidth();
  const [detail, setDetail] = useState<Detail>('detailed');
  const [hovered, setHovered] = useState<number | null>(null);
  const rows = waterfallRows(steps, values, detail);
  const ends = names.map((_, o) => rows.reduce((sum, row) => sum + (row.amounts[o] ?? 0), 0));
  const all: WaterfallRow[] = [...rows, { label: 'End value', amounts: ends }];
  const row = LABEL + names.length * (BAR + 1) + AFTER;
  const H = TOP + all.length * row + AXIS;
  // Each option's running total before each row, then after the last.
  const totals = names.map((_, o) => {
    let sum = 0;
    return [0, ...rows.map((r) => (sum += r.amounts[o] ?? 0))];
  });
  const [low, high] = extent([0, ...totals.flat()], 0.04);
  const view = usePageChart({
    domain: [low, Math.max(high, low + 1e-9)],
    data: ends.map(String).join('|'),
    width: W,
    plot: { left: SIDE, right: SIDE, top: TOP, bottom: AXIS },
  });
  const { plot, x: px } = view;
  const read = all[hovered ?? all.length - 1];
  const last = all.length - 1;
  return (
    <>
      <div className={styles.grid}>
        <PlannerSelect label="Steps" value={detail} options={DETAILS} onChange={setDetail} />
      </div>
      <ChartFrame
        figure={box}
        className={styles.histogram}
        title={
          values === 'real'
            ? 'From the money put in to the end value, real'
            : 'From the money put in to the end value'
        }
        label={`From the money put in to the end value: ${names.join(', ')}`}
        width={W}
        height={H}
        plot={plot}
        view={view}
        readout={
          read !== undefined &&
          `${read.label}: ${names
            .map((name, o) => {
              const v = read.amounts[o] ?? 0;
              return `${name} ${read === all[last] ? shekels(v) : signedShekels(v)}`;
            })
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
                  {shekels(value)}
                </text>
              </g>
            ))}
            {all.map((r, k) => (
              <text key={r.label} className={styles.stepName} x={SIDE} y={TOP + k * row + 12}>
                {r.label}
              </text>
            ))}
          </>
        }
        footer={
          <div className={styles.legend}>
            {names.map((name, o) => (
              <span key={name} className={KEYS[o]}>
                {name}
              </span>
            ))}
          </div>
        }
      >
        <line className={styles.zero} x1={px(0)} x2={px(0)} y1={TOP} y2={H - AXIS} />
        {names.map((name, o) => (
          <g key={name} className={`${styles.marks} ${INKS[o] ?? ''}`}>
            {all.map((r, k) => {
              const from = k === last ? 0 : (totals[o]?.[k] ?? 0);
              const to = k === last ? (ends[o] ?? 0) : (totals[o]?.[k + 1] ?? 0);
              // A step that moves this option nothing has no bar.
              if (from === to) return null;
              return (
                <rect
                  key={r.label}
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
        {all.map((r, k) => (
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
    </>
  );
}
