import { useId, useMemo, useState } from 'react';

import type { LedgerIncome } from '../api/ledger.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { axisRoom, niceTicks, scale } from '../components/plotScale.ts';
import { localToday } from '../components/lessonsView.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import planner from '../planner/Planner.module.css';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { monthsOf, monthStep, yearsOf, type IncomeBar } from './incomeBars.ts';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

const HEIGHT = 240;
const TOP = 12;
const BOTTOM = 24;
const RIGHT = 12;
const TICK_PX = 11;
const AVERAGE = 'Average month of the last 12';
const NET = 'var(--color-series-1)';
const TAX = 'var(--color-series-2)';

const ils = (v: number) => money(v, 'ILS');
/** '2026-03' as 03/2026; a year as it is. */
const named = (when: string) => when.split('-').reverse().join('/');
const top = (b: IncomeBar) => b.net + b.withheld + b.announced;

function said(b: IncomeBar): string {
  const both = b.dividends !== 0 && b.interest !== 0;
  return [
    named(b.when),
    `Received ${ils(b.net)}${both ? ` (dividends ${ils(b.dividends)}, interest ${ils(b.interest)})` : ''}`,
    `Tax withheld ${ils(b.withheld)}`,
    ...(b.announced > 0 ? [`Announced ${ils(b.announced)}, before tax`] : []),
    ...(b.average === null ? [] : [`${AVERAGE} ${ils(b.average)}`]),
  ].join(' · ');
}

/** The dividends and the interest that came in, a bar a month or a year (DH5): what was received,
 *  the tax withheld on it, and ahead only what was announced. */
export function IncomeChart({ income }: { income: LedgerIncome }) {
  const [box, width] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const [by, setBy] = useState<'month' | 'year'>('month');
  const hatch = `hatch${useId().replace(/[^A-Za-z0-9_-]/g, '')}`;
  const months = useMemo(() => monthsOf(income, localToday().slice(0, 7)), [income]);
  const bars = useMemo(() => (by === 'month' ? months : yearsOf(months)), [by, months]);
  const n = bars.length;
  const axisOf = (from: number, to: number) => {
    const seen = bars.slice(Math.floor(from), Math.max(Math.ceil(to), Math.floor(from) + 1));
    const high = Math.max(...seen.map((b) => Math.max(top(b), b.average ?? 0)), 1);
    return { y: scale([0, high * 1.05], [HEIGHT - BOTTOM, TOP]), ticks: niceTicks(0, high, 4) };
  };
  const view = usePageChart({
    // A bar takes the unit from its place to the next.
    domain: [0, Math.max(n, 1)],
    data: `${by}|${String(top(bars.at(-1) ?? ({ net: 0, withheld: 0, announced: 0 } as IncomeBar)))}`,
    width,
    plot: (from, to) => ({
      left: axisRoom(axisOf(from, to).ticks.map(ils), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: BOTTOM,
    }),
  });
  if (n === 0) return null;
  const { plot, x } = view;
  const { y, ticks } = axisOf(view.from, view.to);
  const slot = x(1) - x(0);
  const wide = Math.max(Math.min(slot * 0.75, 48), 1);
  const middle = (i: number) => x(i + 0.5);
  const room = (axisRoom(['00/0000'], TICK_PX * textScale) + 8) / slot;
  const step = by === 'month' ? monthStep(room) : Math.max(Math.ceil(room), 1);
  const names = bars.flatMap((b, i) => {
    const place =
      by === 'month' ? Number(b.when.slice(5)) - 1 + 12 * Number(b.when.slice(0, 4)) : i;
    const inside = middle(i) >= plot.left && middle(i) <= width - RIGHT;
    return place % step === 0 && inside ? [{ i, text: named(b.when) }] : [];
  });
  const read = bars[Math.min(Math.max(Math.floor(view.hover ?? n - 1), 0), n - 1)];
  // With nothing under the pointer, the last month with something in it.
  const shown = view.hover === null ? (bars.findLast((b) => b.net > 0) ?? read) : read;
  const line = bars
    .map((b, i) =>
      b.average === null
        ? ''
        : `${bars[i - 1]?.average == null ? 'M' : 'L'}${String(middle(i))},${String(y(b.average))}`,
    )
    .join('');
  const ahead = bars.some((b) => b.announced > 0);
  return (
    <section className={styles.section} aria-label="Income over time">
      <h2 className={styles.heading}>Income over time</h2>
      <div className={styles.bar}>
        <SegmentedControl
          label="A bar for each"
          options={[
            { value: 'month', label: 'Month' },
            { value: 'year', label: 'Year' },
          ]}
          value={by}
          onChange={setBy}
        />
      </div>
      <ChartFrame
        figure={box}
        className={`${planner.histogram} ${styles.wideChart}`}
        title="Income over time"
        label={`Dividends and interest by ${by}, ${named(bars[0]?.when ?? '')} to ${named(bars.at(-1)?.when ?? '')}: ${ils(bars.reduce((s, b) => s + b.net, 0))} received`}
        width={width}
        height={HEIGHT}
        plot={plot}
        view={view}
        readout={shown && said(shown)}
        axes={
          <>
            {ticks.map((t) => (
              <g key={t}>
                <line
                  className={t === 0 ? styles.zero : styles.grid}
                  x1={plot.left}
                  x2={width - RIGHT}
                  y1={y(t)}
                  y2={y(t)}
                />
                <text className={planner.axisTick} x={plot.left - 4} y={y(t) + 4} textAnchor="end">
                  {ils(t)}
                </text>
              </g>
            ))}
            {names.map(({ i, text }) => (
              <text
                key={text}
                className={planner.axisTick}
                x={middle(i)}
                y={HEIGHT - 6}
                textAnchor="middle"
              >
                {text}
              </text>
            ))}
          </>
        }
        footer={
          <div className={styles.key}>
            <span>
              <i style={{ background: NET }} />
              Received
            </span>
            <span>
              <i style={{ background: TAX }} />
              Tax withheld
            </span>
            {ahead && (
              <span>
                <i className={styles.aheadKey} />
                Announced, before tax
              </span>
            )}
            {line !== '' && (
              <span>
                <i className={styles.lineKey} />
                {AVERAGE}
              </span>
            )}
          </div>
        }
      >
        <defs>
          <pattern
            id={hatch}
            width={6}
            height={6}
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <line className={styles.hatch} x1={0} x2={0} y1={0} y2={6} />
          </pattern>
        </defs>
        {bars.map((b, i) => {
          let from = 0;
          return (
            <g key={b.when} data-bar={b.when}>
              {(
                [
                  ['Received', b.net, NET],
                  ['Tax withheld', b.withheld, TAX],
                  ['Announced, before tax', b.announced, `url(#${hatch})`],
                ] as const
              ).map(([kind, value, fill]) => {
                if (value <= 0) return null;
                const low = from;
                from += value;
                return (
                  <rect
                    key={kind}
                    data-series={kind}
                    data-filled={fill.startsWith('url') ? undefined : ''}
                    className={fill.startsWith('url') ? styles.ahead : styles.band}
                    style={{ fill }}
                    x={middle(i) - wide / 2}
                    width={wide}
                    y={y(from)}
                    height={Math.max(y(low) - y(from), 0.5)}
                  />
                );
              })}
            </g>
          );
        })}
        {line !== '' && <path className={styles.overLine} data-series={AVERAGE} d={line} />}
      </ChartFrame>
      <p className={styles.note}>
        In shekels at each day’s rate, with the interest on cash.
        {ahead &&
          ' Ahead, only dividends the calendar knows of, times your units: nothing is guessed.'}
      </p>
    </section>
  );
}
