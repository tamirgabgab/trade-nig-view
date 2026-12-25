import { useState } from 'react';

import { isIntraday } from '../api/bars.ts';
import { MAX_PERIODS, type Period } from '../chart/barsByTime.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useCursorStore } from '../store/cursorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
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

/** An earlier period of the symbol over its chart (WV2): a year, A over B, or exact dates. */
export function PeriodDialog() {
  const open = useUiStore((s) => s.modal === 'period');
  const { shown, attrs, key } = usePresence(open ? true : null);
  return shown === null ? null : <PeriodForm key={key} attrs={attrs} />;
}

function PeriodForm({ attrs }: { attrs: OverlayAttrs }) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const data = useChartDataStore((s) => s.data);
  const cursors = cursorPeriod(useCursorStore());
  const zone = data?.zone ?? DEFAULT_EXCHANGE_ZONE;
  const [today] = useState(() => Date.now() / 1000); // before any bar is loaded
  const dayAt = (i: number) => localDate(data?.bars.at(i)?.time ?? today, zone);
  const [first, now] = [Number(dayAt(0).slice(0, 4)), Number(dayAt(-1).slice(0, 4))];
  // Daily and longer bars are loaded to their first years; minutes load as they are needed.
  const count = isIntraday(interval) ? YEARS_ON_INTRADAY : Math.max(1, now - first);
  const years = Array.from({ length: count }, (_, i) => now - 1 - i);

  const [picked, setPicked] = useState(cursors === null ? String(now - 1) : 'cursors');
  const [period, setPeriod] = useState<Period>(
    cursors?.period ?? wholeYear(now - 1, `${String(now)}-01-01`),
  );
  const [error, setError] = useState<string | null>(null);
  const { start, end, over } = period;
  const day = (time: Period['start']) => localDate(time, zone);

  const close = () => {
    useUiStore.getState().closeModal('period');
  };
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
      onClose={close}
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
            close();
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
          <Button onClick={close}>Cancel</Button>
          <Button type="submit" variant="primary">
            Draw the period
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
