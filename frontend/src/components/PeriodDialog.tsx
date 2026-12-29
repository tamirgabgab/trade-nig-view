import { useState } from 'react';

import { isIntraday } from '../api/bars.ts';
import { inReach, MAX_PERIODS, type Period } from '../chart/barsByTime.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartReady } from '../store/chartLoad.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import { addDays } from './calendar.ts';
import confirm from './ConfirmDialog.module.css';
import { DateField } from './DateField.tsx';
import field from './Field.module.css';
import { localDate } from './formatClock.ts';
import { ModalShell } from './ModalShell.tsx';
import dialog from './PeriodDialog.module.css';
import styles from './NameDialog.module.css';
import { symbolName } from './symbolName.ts';
import { DEFAULT_EXCHANGE_ZONE } from './useChartMarks.ts';
import { cursorPeriod } from './useCursors.ts';
import { usePresence, type OverlayAttrs } from './usePresence.ts';

const YEARS_ON_INTRADAY = 10;

const wholeYear = (year: number, over: Period['over']): Period => ({
  start: `${String(year)}-01-01`,
  end: `${String(year)}-12-31`,
  over,
});

/** The month before `day`'s, drawn from the first of its month. */
const lastMonth = (day: string): Period => {
  const over = `${day.slice(0, 8)}01`;
  const end = addDays(over, -1);
  return { start: `${end.slice(0, 8)}01`, end, over };
};

/** An earlier period of the symbol over its chart (WV2): a year, A over B, or exact dates. */
export function PeriodDialog() {
  const open = useUiStore((s) => s.modal === 'period');
  const { shown, attrs, key } = usePresence(open ? true : null);
  // The form starts from the chart's bars: a page opened first has not loaded them (DH2).
  const ready = useChartReady(open);
  if (shown === null) return null;
  if (ready) return <PeriodForm key={key} attrs={attrs} />;
  return (
    <ModalShell title="An earlier period" attrs={attrs} onClose={closePeriod}>
      <p className={styles.form} role="status" data-late="">
        Loading the chart…
      </p>
    </ModalShell>
  );
}

const closePeriod = () => {
  useUiStore.getState().closeModal('period');
};

function PeriodForm({ attrs }: { attrs: OverlayAttrs }) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const data = useChartDataStore((s) => s.data);
  const bars = data?.bars ?? [];
  const cursors = cursorPeriod(bars, data?.cursors ?? { A: null, B: null });
  const zone = data?.zone ?? DEFAULT_EXCHANGE_ZONE;
  const [today] = useState(() => Date.now() / 1000); // before any bar is loaded
  const dayAt = (i: number) => localDate(bars.at(i)?.time ?? today, zone);
  const [first, now] = [dayAt(0), Number(dayAt(-1).slice(0, 4))];
  // Daily and longer bars are loaded to their first years, the one of a listing not whole; minutes
  // load as they are needed, as far back as they can be.
  const whole = Number(first.slice(0, 4)) + (first.slice(5) > '01-10' ? 1 : 0);
  const count = isIntraday(interval) ? YEARS_ON_INTRADAY : Math.max(0, now - whole);
  const years = Array.from({ length: count }, (_, i) => now - 1 - i).filter((year) =>
    inReach(bars, `${String(year)}-01-01`),
  );

  const [picked, setPicked] = useState(
    cursors !== null ? 'cursors' : years.length > 0 ? String(now - 1) : 'dates',
  );
  const [period, setPeriod] = useState<Period>(
    cursors?.period ??
      (years.length > 0 ? wholeYear(now - 1, `${String(now)}-01-01`) : lastMonth(dayAt(-1))),
  );
  const [error, setError] = useState<string | null>(null);
  const { start, end, over } = period;
  const day = (time: Period['start']) => localDate(time, zone);

  const pick = (choice: string) => {
    setPicked(choice);
    setError(null);
    if (choice === 'cursors' && cursors !== null) setPeriod(cursors.period);
    else if (choice !== 'dates') setPeriod(wholeYear(Number(choice), `${String(now)}-01-01`));
  };
  const change = (changes: Partial<Period>) => {
    setPicked('dates');
    setError(null);
    setPeriod({ ...period, ...changes });
  };

  return (
    <ModalShell
      title={`An earlier period over ${symbolName(symbol)}`}
      attrs={attrs}
      onClose={closePeriod}
      guide="guide-chart#an-earlier-period-over-the-chart"
      className={confirm.confirm}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          const instants = typeof start === 'number' && typeof over === 'number';
          if (instants ? start >= over : day(start) >= day(over)) {
            setError('Choose a first day before the day it is drawn from.');
          } else if (end !== null && end < day(start)) {
            setError('Choose a last day on or after the first one.');
          } else if (useChartStore.getState().periods.length >= MAX_PERIODS) {
            setError(`${String(MAX_PERIODS)} earlier periods at most: remove one first.`);
          } else {
            useChartStore.getState().addPeriod(period);
            closePeriod();
          }
        }}
      >
        <label className={field.field}>
          Period
          <select
            value={picked}
            onChange={(event) => {
              pick(event.target.value);
            }}
          >
            {cursors !== null && <option value="cursors">Cursors: {cursors.label}</option>}
            {years.map((year) => (
              <option key={year}>{year}</option>
            ))}
            <option value="dates">Exact dates</option>
          </select>
        </label>
        <div className={dialog.dates}>
          <span className={field.field}>
            <span aria-hidden="true">First day</span>
            <DateField
              label="First day"
              value={day(start)}
              onChange={(value) => {
                change({ start: value });
              }}
            />
          </span>
          <span className={field.field}>
            <span aria-hidden="true">Last day (optional)</span>
            <DateField
              label="Last day (optional)"
              value={end ?? ''}
              optional
              onChange={(value) => {
                change({ end: value === '' ? null : value });
              }}
            />
          </span>
          <span className={field.field}>
            <span aria-hidden="true">Drawn from</span>
            <DateField
              label="Drawn from"
              value={day(over)}
              onChange={(value) => {
                change({ over: value });
              }}
            />
          </span>
        </div>
        <p
          key={error}
          className={error === null ? styles.label : styles.error}
          role={error === null ? undefined : 'alert'}
        >
          {error ??
            'Its first bar is drawn on the first bar from that day on, its second on the next. With no last day it ends where it is drawn from.'}
        </p>
        <div className={confirm.actions}>
          <Button onClick={closePeriod}>Cancel</Button>
          <Button type="submit" variant="primary">
            Draw the period
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
