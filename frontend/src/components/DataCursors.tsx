import { ChevronLeft, ChevronRight, X } from 'lucide-react';

import { MAX_PERIODS } from '../chart/barsByTime.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import type { ChartData } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useCursorStore, type CursorName } from '../store/cursorStore.ts';
import { barValues, outputValues, type BarValue } from './barValues.ts';
import { Button } from './Button.tsx';
import styles from './DataCursors.module.css';
import { DateField } from './DateField.tsx';
import { formatBarTime, localDate } from './formatClock.ts';
import { plural } from './formatNumber.ts';
import { IconButton } from './IconButton.tsx';
import { CURSORS, cursorPeriod, placeCursors } from './useCursors.ts';

/**
 * The cursors A and B in the Data window (WV2, ADR 0260): where each stands (a date, and one bar
 * back or forward), and every value of the chart at A, at B, and from A to B.
 */
export function DataCursors({ data, timeZone }: { data: ChartData; timeZone: string }) {
  const cursors = useCursorStore();
  const addPeriod = useChartStore((s) => s.addPeriod);
  const full = useChartStore((s) => s.periods.length >= MAX_PERIODS);
  const { bars, zone = timeZone } = data;
  if (cursors.A === null && cursors.B === null) {
    return (
      <Button size="sm" className={styles.place} onClick={placeCursors}>
        Place cursors A and B
      </Button>
    );
  }
  const at = data.cursors ?? { A: null, B: null };
  const day = (i: number) => localDate(bars[i]?.time ?? 0, zone);

  const field = (name: CursorName) => {
    const time = cursors[name];
    const index = at[name];
    const step = (by: number) => {
      const bar = index === null ? undefined : bars[index + by];
      return {
        disabled: bar === undefined,
        onClick: () => {
          if (bar !== undefined) cursors.place(name, bar.time);
        },
      };
    };
    return (
      <div key={name} className={styles.cursor}>
        <span className={styles.name} aria-hidden="true">
          {name}
        </span>
        <DateField
          label={`Cursor ${name}`}
          value={time === null ? '' : localDate(time, zone)}
          min={day(0)}
          max={day(bars.length - 1)}
          optional
          onChange={(date) => {
            cursors.place(name, date === '' ? null : date);
          }}
        />
        <IconButton
          label={`Cursor ${name} one bar back`}
          icon={<ChevronLeft size={16} aria-hidden="true" />}
          {...step(-1)}
        />
        <IconButton
          label={`Cursor ${name} one bar forward`}
          icon={<ChevronRight size={16} aria-hidden="true" />}
          tooltipSide="bottom-end"
          {...step(1)}
        />
      </div>
    );
  };

  const [a, b] = [at.A, at.B];
  const row = ({ label, color, at: value, text, change }: BarValue, name = label) => {
    const [from, to] = [a === null ? null : value(a), b === null ? null : value(b)];
    return (
      <tr key={label}>
        <th scope="row">{name}</th>
        <td style={{ color }}>{text(from)}</td>
        <td style={{ color }}>{text(to)}</td>
        <td>{change(from, to)}</td>
      </tr>
    );
  };
  const drawable = cursorPeriod(bars, at);
  const outside = CURSORS.filter((name) => cursors[name] !== null && at[name] === null);

  return (
    <section className={styles.cursors} aria-label="Cursors">
      <div className={styles.head}>
        <h3>Cursors</h3>
        <IconButton
          label="Remove the cursors"
          icon={<X size={16} aria-hidden="true" />}
          tooltipSide="bottom-end"
          onClick={cursors.clear}
        />
      </div>
      {CURSORS.map(field)}
      {outside.map((name) => (
        <p key={name} className={styles.note} role="status">
          {name} is outside the bars shown.
        </p>
      ))}
      {a !== null && b !== null && (
        <p className={styles.span}>
          <span>
            {formatBarTime(bars[a]?.time ?? 0, timeZone)} →{' '}
            {formatBarTime(bars[b]?.time ?? 0, timeZone)}
          </span>
          <span>
            {plural(Math.abs(b - a), 'bar')}, {between(bars[a]?.time, bars[b]?.time)}
          </span>
        </p>
      )}
      {drawable !== null && (
        <Button
          size="sm"
          className={styles.draw}
          disabled={full}
          title={
            full ? `${String(MAX_PERIODS)} earlier periods at most: remove one first` : undefined
          }
          onClick={() => {
            addPeriod(drawable.period);
          }}
        >
          Draw {drawable.label}
        </Button>
      )}
      {(a !== null || b !== null) && (
        <table className={styles.table}>
          <thead>
            <tr>
              <th scope="col">Value</th>
              <th scope="col">A</th>
              <th scope="col">B</th>
              <th scope="col">B − A</th>
            </tr>
          </thead>
          <tbody>{barValues(data).map((value) => row(value))}</tbody>
          {data.views.map((view) => {
            const values = outputValues(view, data.decimals);
            const [only] = values;
            return (
              <tbody key={view.instance.uid}>
                {values.length === 1 && only !== undefined ? (
                  row(only, view.label)
                ) : (
                  <>
                    {values.length > 1 && (
                      <tr>
                        <th scope="rowgroup" colSpan={4}>
                          {view.label}
                        </th>
                      </tr>
                    )}
                    {values.map((value) => row(value))}
                  </>
                )}
              </tbody>
            );
          })}
        </table>
      )}
    </section>
  );
}

const DAY = 86_400;

/** The time from one bar to another: "42 days", under a day in hours or minutes. */
function between(from: ChartData['bars'][number]['time'] = 0, to: typeof from = 0): string {
  const seconds = Math.abs(barSeconds(to) - barSeconds(from));
  if (seconds >= DAY || seconds === 0) return plural(Math.round(seconds / DAY), 'day');
  if (seconds >= 3600) return plural(Math.round(seconds / 3600), 'hour');
  return seconds >= 60
    ? plural(Math.round(seconds / 60), 'minute')
    : plural(Math.round(seconds), 'second');
}
