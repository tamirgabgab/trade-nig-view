import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { around, closest, usePageChart } from '../components/pageChart/usePageChart.ts';
import { niceTicks, scale } from '../components/plotScale.ts';
import styles from './Planner.module.css';
import { yearsNumber } from './plannerFormat.ts';
import { useChartWidth } from './useChartWidth.ts';

const TOP = 12;
const PLOT = 130;
const AXIS = 24;
const SIDE = 10;
const H = TOP + PLOT + AXIS;

export interface BandPoint {
  /** Years from the start. */
  year: number;
  value: number;
  /** Ranges around the value, the widest first. */
  bands: readonly (readonly [number, number])[];
  /** What it is read as in place of its year. */
  when?: string;
}

interface PlannerBandChartProps {
  /** The accessible name of the chart. */
  label: string;
  points: readonly BandPoint[];
  /** The top of the scale (the bottom is zero); the highest band by default. */
  top?: number;
  format: (value: number) => string;
  /** The legend: the line, then each band. */
  legend: readonly string[];
  /** The share of each point that is drawn, not history (M6): the line fades with it. */
  drawn?: readonly number[] | undefined;
  /** The year the drawn months begin, when there is one for every realization. */
  marker?: number | undefined;
  /** The legend of the faded line. */
  drawnLegend?: string | undefined;
  /** A level marked across the chart, with its name. */
  reference?: { value: number; label: string } | undefined;
  /** Single values over the bands (TY10's actual balances), each with its words. */
  dots?: readonly { year: number; value: number; said: string }[] | undefined;
  /** The legend of the dots. */
  dotsLegend?: string | undefined;
}

/** A line over the years with bands around it: a share still paying, an income fan. The pointer
 *  reads the year nearest it; a drag zooms to a range of years (UT6). */
export function PlannerBandChart({
  label,
  points,
  top,
  format,
  legend,
  drawn,
  marker,
  drawnLegend,
  reference,
  dots = [],
  dotsLegend,
}: PlannerBandChartProps) {
  const [box, W] = useChartWidth();
  const last = points.at(-1)?.year ?? 1;
  const first = points[0]?.year ?? 0;
  const view = usePageChart({
    domain: [first, Math.max(last, first + 1e-9)],
    data: String(points.at(-1)?.value),
    width: W,
    plot: { left: SIDE, right: SIDE, top: TOP, bottom: AXIS },
  });
  const { plot, x: px } = view;
  const shown = around(points, (p) => p.year, view.from, view.to);
  const highest =
    top ??
    Math.max(
      ...shown.flatMap((p) => [p.value, ...p.bands.flat()]),
      ...dots.filter((d) => d.year >= view.from && d.year <= view.to).map((d) => d.value),
      1,
    ) * 1.06;
  const py = scale([0, highest], [TOP + PLOT, TOP]);
  // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
  const at = (year: number, value: number) => `${px(year).toFixed(1)},${py(value).toFixed(1)}`;
  const slot = (W - 2 * SIDE) / Math.max(points.length - 1, 1);
  const depth = points[0]?.bands.length ?? 0;
  /** A point in words: its year, its value and each band. */
  const said = (p: BandPoint) =>
    `${p.when ?? `Year ${yearsNumber(p.year)}`}: ${format(p.value)}` +
    p.bands.map(([low, high]) => `; ${format(low)} to ${format(high)}`).join('');
  const hover = closest(
    points.map((p) => p.year),
    view.hover,
  );
  const read = points[hover ?? points.length - 1];
  // Whole years; zoomed inside one, the window's ends instead.
  const whole = niceTicks(view.from, view.to, 6).filter((year) => Number.isInteger(year));
  const yearTicks = view.zoomed && whole.length < 2 ? [view.from, view.to] : whole;

  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title={label}
      label={label}
      width={W}
      height={H}
      plot={plot}
      view={view}
      cursor={hover === null || read === undefined ? null : px(read.year)}
      readout={read !== undefined && said(read)}
      axes={
        <g className={styles.lineX}>
          {niceTicks(0, highest, 3)
            .filter((value) => value > 0 && py(value) > TOP + 8)
            .map((value) => (
              <g key={value} className={styles.grid}>
                <line x1={SIDE} x2={W - SIDE} y1={py(value)} y2={py(value)} />
                <text className={styles.axisTick} x={W - SIDE} y={py(value) - 4} textAnchor="end">
                  {format(value)}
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
          {yearTicks.map((year) => (
            <text
              key={year}
              className={styles.axisTick}
              x={px(year)}
              y={H - 7}
              textAnchor={year <= view.from ? 'start' : year >= view.to ? 'end' : 'middle'}
            >
              {`Year ${yearsNumber(year)}`}
            </text>
          ))}
        </g>
      }
      footer={
        <div className={styles.legend}>
          {legend.map((text, index) => (
            <span key={text} className={index === 0 ? styles.keyLineX : styles.keyBand}>
              {text}
            </span>
          ))}
          {drawnLegend !== undefined && <span className={styles.keyXForced}>{drawnLegend}</span>}
          {dotsLegend !== undefined && <span className={styles.keyDot}>{dotsLegend}</span>}
        </div>
      }
    >
      <g className={styles.lineX}>
        {Array.from({ length: depth }, (_, band) => (
          <polygon
            key={band}
            className={styles.band}
            data-series={legend[band + 1]}
            points={[
              ...points.map((p) => at(p.year, p.bands[band]?.[1] ?? p.value)),
              ...points.toReversed().map((p) => at(p.year, p.bands[band]?.[0] ?? p.value)),
            ].join(' ')}
          />
        ))}
        {reference !== undefined && reference.value < highest && (
          <g className={styles.marker}>
            <line x1={SIDE} x2={W - SIDE} y1={py(reference.value)} y2={py(reference.value)} />
            <text x={SIDE + 4} y={py(reference.value) - 4}>
              {reference.label}
            </text>
          </g>
        )}
        {drawn === undefined ? (
          <polyline
            data-series={legend[0]}
            points={points.map((p) => at(p.year, p.value)).join(' ')}
          />
        ) : (
          // A segment a step, lighter the more of its realizations are drawn.
          points.slice(1).map((p, index) => {
            const before = points[index] ?? p;
            return (
              <polyline
                key={p.year}
                data-series={legend[0]}
                points={`${at(before.year, before.value)} ${at(p.year, p.value)}`}
                opacity={1 - 0.65 * (drawn[index + 1] ?? 0)}
              />
            );
          })
        )}
        {marker !== undefined && marker > first && marker < last && (
          <g className={styles.marker}>
            <line x1={px(marker)} x2={px(marker)} y1={TOP} y2={TOP + PLOT} />
            <text x={px(marker) + 4} y={TOP + 10}>
              Drawn from here: assumptions only
            </text>
          </g>
        )}
        {dots.map((d) => (
          <circle key={d.year} className={styles.dot} cx={px(d.year)} cy={py(d.value)} r={4}>
            <title>{d.said}</title>
          </circle>
        ))}
        {points.map((p) => (
          // A column a point to hover: the line itself is too thin a target.
          <rect
            key={p.year}
            className={styles.hover}
            x={px(p.year) - slot / 2}
            width={slot}
            y={TOP}
            height={PLOT}
          >
            <title>{said(p)}</title>
          </rect>
        ))}
      </g>
    </ChartFrame>
  );
}
