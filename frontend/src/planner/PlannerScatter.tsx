import { useState } from 'react';

import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import styles from './Planner.module.css';
import { PlannerSelect } from './PlannerSelect.tsx';
import { A_STEPS as SHADES, quartiles, step, type ScatterColour } from './plannerCharts.ts';
import { useChartWidth } from './useChartWidth.ts';

const TOP = 12;
const PLOT = 230;
const AXIS = 24;
const SIDE = 10;
const H = TOP + PLOT + AXIS;
/**
 * One point per world or history start (TY8): x is A's objective, y is B's, so a point above the
 * diagonal is a realization B wins. Its colour is a select's measure in four quartile steps; a
 * point without one is grey. A click asks for that realization's paths (`onPick`).
 */
export function PlannerScatter({
  x,
  y,
  names,
  measure,
  format,
  colours,
  item,
  picked,
  onPick,
}: {
  x: readonly number[];
  y: readonly number[];
  names: readonly [string, string];
  /** What the axes measure, in words. */
  measure: string;
  format: (value: number) => string;
  colours: readonly ScatterColour[];
  /** A point's name: a world's number or a start's date. */
  item: (index: number) => string;
  picked: number | null;
  onPick: (index: number) => void;
}) {
  const [box, W] = useChartWidth();
  const [by, setBy] = useState(colours[0]?.[0] ?? '');
  const [hovered, setHovered] = useState<number | null>(null);
  const colour = colours.find(([id]) => id === by) ?? colours[0];
  const values = colour?.[2] ?? [];
  const edges = quartiles(values);
  const [low, high] = extent([...x, ...y], 0.06);
  const view = usePageChart({
    domain: [low, Math.max(high, low + 1e-9)],
    data: `${String(x.at(-1))}|${String(y.at(-1))}`,
    width: W,
    plot: { left: SIDE, right: SIDE, top: TOP, bottom: AXIS },
  });
  const { plot, x: px } = view;
  const inside = y.filter((_, i) => (x[i] ?? 0) >= view.from && (x[i] ?? 0) <= view.to);
  const [bottom, top] = view.zoomed ? extent([...inside, view.from, view.to], 0.06) : [low, high];
  const py = scale([bottom, top], [TOP + PLOT, TOP]);
  const shade = (i: number) => {
    const v = values[i];
    return v === null || v === undefined ? styles.unknown : SHADES[step(v, edges)];
  };
  const read = hovered ?? picked;
  const said = (i: number) => {
    const v = values[i];
    const tail =
      colour === undefined || v === null || v === undefined
        ? ''
        : ` · ${colour[1]} ${colour[3](v)}`;
    return `${item(i)}: ${names[0]} ${format(x[i] ?? 0)} · ${names[1]} ${format(y[i] ?? 0)}${tail}`;
  };
  // The picked point last, over the others.
  const order = x.map((_, i) => i).filter((i) => i !== picked);
  if (picked !== null && picked < x.length) order.push(picked);
  const scaleText = colour === undefined ? [] : [...edges, null];
  return (
    <>
      {colours.length > 1 && (
        <div className={styles.grid}>
          <PlannerSelect
            label="Colour by"
            value={colour?.[0] ?? ''}
            options={colours.map(([id, name]) => [id, name] as const)}
            onChange={setBy}
          />
        </div>
      )}
      <ChartFrame
        figure={box}
        className={styles.histogram}
        title={`${names[0]} against ${names[1]}`}
        label={`${measure}: ${names[0]} across, ${names[1]} up, one point each`}
        width={W}
        height={H}
        plot={plot}
        view={view}
        readout={read === null ? `Click a point to see its paths` : said(read)}
        axes={
          <>
            {niceTicks(bottom, top, 3)
              .filter((value) => py(value) > TOP + 8 && py(value) < TOP + PLOT - 8)
              .map((value) => (
                <g key={value} className={styles.grid}>
                  <line x1={SIDE} x2={W - SIDE} y1={py(value)} y2={py(value)} />
                  <text className={styles.axisTick} x={SIDE} y={py(value) - 4}>
                    {`${names[1]} ${format(value)}`}
                  </text>
                </g>
              ))}
            <line
              className={styles.baseline}
              x1={SIDE}
              x2={W - SIDE}
              y1={TOP + PLOT}
              y2={TOP + PLOT}
            />
            {niceTicks(view.from, view.to, Math.max(2, Math.round(W / 160))).map((value) => (
              <text
                key={value}
                className={styles.axisTick}
                x={px(value)}
                y={H - 7}
                textAnchor={px(value) < 60 ? 'start' : px(value) > W - 60 ? 'end' : 'middle'}
              >
                {format(value)}
              </text>
            ))}
          </>
        }
        footer={
          <div className={styles.scale}>
            <span>{`Across: ${names[0]}, up: ${names[1]}; above the line ${names[1]} wins.`}</span>
            {colour !== undefined &&
              scaleText.map((edge, s) => (
                <span key={s}>
                  <i className={`${styles.swatch} ${SHADES[s] ?? ''}`} />
                  {s === 0
                    ? `${colour[1]} up to ${colour[3](edges[0] ?? 0)}`
                    : edge === null
                      ? `above ${colour[3](edges[2] ?? 0)}`
                      : `to ${colour[3](edge)}`}
                </span>
              ))}
          </div>
        }
      >
        <line className={styles.diagonal} x1={px(low)} y1={py(low)} x2={px(high)} y2={py(high)} />
        <g className={styles.points}>
          {order.map((i) => (
            <circle
              key={i}
              className={`${shade(i) ?? ''} ${i === picked ? styles.picked : ''}`}
              cx={px(x[i] ?? 0)}
              cy={py(y[i] ?? 0)}
              r={i === picked ? 6 : 4}
              aria-label={item(i)}
              // Not the zoom's drag: a press on a point is its click.
              onPointerDown={(event) => {
                event.stopPropagation();
              }}
              onPointerEnter={() => {
                setHovered(i);
              }}
              onPointerLeave={() => {
                setHovered(null);
              }}
              onClick={() => {
                onPick(i);
              }}
            />
          ))}
        </g>
      </ChartFrame>
    </>
  );
}
