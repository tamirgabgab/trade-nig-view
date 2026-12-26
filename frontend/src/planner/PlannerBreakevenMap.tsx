import { useState } from 'react';

import type { BreakevenMap } from '../api/planner.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { scale } from '../components/plotScale.ts';
import { objectiveLabel, objectiveValue } from './objective.ts';
import styles from './Planner.module.css';
import { inline, percent, shekels, signedShekels } from './plannerFormat.ts';
import { A_STEPS, B_STEPS, cellValue, lineParts, shadeOf, type Values } from './plannerCharts.ts';
import { useChartWidth } from './useChartWidth.ts';

const TOP = 8;
const CELL = 14;
const AXIS = 24;
const LEFT = 48;
const RIGHT = 10;
/**
 * The pair's difference over a grid of constant yearly appreciation (across) and market return
 * (up), TY9: blue where the pair's first option ends ahead, orange where the second does, grey at
 * zero; the line where the two end equal, a row's breakeven; and the plan as typed as a dot. The
 * pointer reads a cell; a drag zooms across.
 */
export function PlannerBreakevenMap({
  map,
  names,
  values,
}: {
  map: BreakevenMap;
  names: readonly [string, string];
  values: Values;
}) {
  const [box, W] = useChartWidth();
  const [hovered, setHovered] = useState<[number, number] | null>(null);
  const across = map.appreciations;
  const up = map.market_returns;
  const da = (across[1] ?? 0.01) - (across[0] ?? 0);
  const dm = (up[1] ?? 0.01) - (up[0] ?? 0);
  const [a0, a1] = [(across[0] ?? 0) - da / 2, (across.at(-1) ?? 0) + da / 2];
  const [m0, m1] = [(up[0] ?? 0) - dm / 2, (up.at(-1) ?? 0) + dm / 2];
  const plotH = up.length * CELL;
  const H = TOP + plotH + AXIS;
  const view = usePageChart({
    domain: [a0, a1],
    data: String(map.line.at(-1)),
    width: W,
    plot: { left: LEFT, right: RIGHT, top: TOP, bottom: AXIS },
  });
  const { plot, x: px } = view;
  const py = scale([m0, m1], [TOP + plotH, TOP]);
  const kind = map.objective;
  const said = (v: number) => (kind === 'end_value' ? signedShekels(v) : objectiveValue(kind, v));
  const size = (v: number) => (kind === 'end_value' ? shekels(v) : objectiveValue(kind, v));
  const largest = Math.max(
    ...map.cells.flat().map((cell) => (cell === null ? 0 : Math.abs(cellValue(map, cell, values)))),
  );
  const today = map.today;
  // A point off the grid is drawn on its edge cell, whole, and said to be off.
  const onGrid = (v: number, lo: number, hi: number, first: number, last: number) =>
    v >= lo && v <= hi ? v : Math.min(Math.max(v, first), last);
  const dot = today && {
    a: onGrid(today.appreciation, a0, a1, across[0] ?? 0, across.at(-1) ?? 0),
    m: onGrid(today.market_return, m0, m1, up[0] ?? 0, up.at(-1) ?? 0),
  };
  const off =
    today !== null &&
    dot !== null &&
    (dot.a !== today.appreciation || dot.m !== today.market_return);
  const read = (() => {
    if (hovered === null) return 'Point at a cell to read it';
    const [r, c] = hovered;
    const where = `Appreciation ${percent(across[c])}, market return ${percent(up[r])}`;
    const cell = map.cells[r]?.[c] ?? null;
    if (cell === null) return `${where}: the plan cannot run here`;
    return `${where}: ${names[0]} minus ${inline(names[1])} ${said(cellValue(map, cell, values))}`;
  })();
  const several = map.solutions.some((row) => row.length > 1);
  const minus = `${names[0]} minus ${inline(names[1])}`;
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title="Breakeven map"
      label={`Breakeven map: ${minus} by appreciation across and market return up`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      readout={read}
      axes={
        <>
          {up.map((m, r) =>
            r % 2 === 0 ? (
              <text key={m} className={styles.axisTick} x={LEFT - 4} y={py(m) + 4} textAnchor="end">
                {percent(m)}
              </text>
            ) : null,
          )}
          {across
            .filter((a, c) => c % 2 === 0 && a >= view.from && a <= view.to)
            .map((a) => (
              <text key={a} className={styles.axisTick} x={px(a)} y={H - 7} textAnchor="middle">
                {percent(a)}
              </text>
            ))}
        </>
      }
      footer={
        <>
          <div className={styles.scale}>
            <span>{`${names[1]} ahead, up to ${size(largest)}`}</span>
            {[...B_STEPS.toReversed(), styles.even, ...A_STEPS].map((shade) => (
              <i key={shade} className={`${styles.swatch} ${shade ?? ''}`} />
            ))}
            <span>{`${names[0]} ahead, up to ${size(largest)}`}</span>
          </div>
          <p className={styles.note}>
            Across: each apartment’s yearly appreciation. Up: the market’s yearly return. The line
            is where the two{' '}
            {kind === 'end_value' ? 'end equal' : `score equal by ${inline(objectiveLabel(kind))}`}
            {today !== null &&
              `; the dot is the plan as typed (appreciation ${percent(today.appreciation)}, market return ${percent(today.market_return)})`}
            .{off && ' Its point is off the map: it is drawn on the edge.'}
            {several && ' On a market return where they are equal more than once, each is a dot.'}
          </p>
        </>
      }
    >
      <g className={styles.cells}>
        {map.cells.map((row, r) =>
          row.map((cell, c) => {
            const a = across[c] ?? 0;
            const m = up[r] ?? 0;
            return (
              <rect
                key={`${String(r)}:${String(c)}`}
                className={
                  cell === null ? styles.hover : shadeOf(cellValue(map, cell, values), largest)
                }
                x={px(a - da / 2)}
                width={px(a + da / 2) - px(a - da / 2)}
                y={py(m + dm / 2)}
                height={CELL}
                onPointerEnter={() => {
                  setHovered([r, c]);
                }}
                onPointerLeave={() => {
                  setHovered(null);
                }}
              />
            );
          }),
        )}
      </g>
      <g className={styles.evenLine}>
        {lineParts(map.line, up).map((part) => {
          // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
          const points = part.map(([a, m]) => `${px(a).toFixed(1)},${py(m).toFixed(1)}`).join(' ');
          return (
            <g key={points}>
              <polyline className={styles.halo} points={points} />
              <polyline data-series="Equal" points={points} />
            </g>
          );
        })}
        {map.solutions.map((row, r) =>
          row.length > 1
            ? row.map((a) => <circle key={a} cx={px(a)} cy={py(up[r] ?? 0)} r={3} />)
            : null,
        )}
      </g>
      {dot !== null && (
        <g className={styles.today}>
          <circle cx={px(dot.a)} cy={py(dot.m)} r={5}>
            <title>The plan as typed</title>
          </circle>
        </g>
      )}
    </ChartFrame>
  );
}
