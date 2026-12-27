import { useQuery } from '@tanstack/react-query';

import { hindsightDeposits } from '../../api/hindsight.ts';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import { useDebounced } from '../../components/lab/useDebounced.ts';
import { readAmounts, toHindsight, useHindsightStore } from '../../store/hindsightStore.ts';
import { dayOf } from '../plannerCharts.ts';
import styles from '../Planner.module.css';
import { PlannerFold } from '../PlannerFold.tsx';
import { HindsightBars } from './HindsightBars.tsx';

/** Every deposit the form asks for, drawn before a run (MX5). One deposit is on screen already. */
export function HindsightDeposits() {
  const form = useHindsightStore((s) => s.form);
  const { deposits = [], recurring = [], end = null, inflation } = toHindsight(form);
  const typed = form.every.every((r) => r.change !== 'list' || readAmounts(r.amounts) !== null);
  const many = typed && deposits.length + 2 * recurring.length > 1;
  const asked = useDebounced({ deposits, recurring, end, inflation }, 400);
  const { data } = useQuery({
    queryKey: ['planner', 'hindsight', 'deposits', asked],
    queryFn: ({ signal }) => hindsightDeposits(asked, signal),
    enabled: many,
    placeholderData: (before) => before,
    retry: false,
  });
  // A form that cannot run says why under its input, or once it is run.
  if (!many || data === undefined || data.dates.length < 2) return null;
  const { dates, amounts, total, end: until } = data;
  const money = (value: number) =>
    format(value, 'money', { currency: form.currency === 'ILS' ? '₪' : '$' });
  const bars = dates.map((date, k) => {
    const value = amounts[k] ?? 0;
    return {
      from: dayOf(date),
      to: dayOf(date) + 1,
      value,
      text: `${formatDay(date)} · ${money(value)}`,
    };
  });
  return (
    <PlannerFold
      title="All the deposits"
      state={`${format(dates.length, 'count')} deposits, ${money(total)} in all`}
      initiallyOpen
    >
      <HindsightBars
        title="All the deposits"
        label={`${String(dates.length)} deposits until ${formatDay(until)}, ${money(total)} in all`}
        bars={bars}
        money={money}
        until={dayOf(until)}
        least={5}
      />
      {form.end !== until && (
        <p className={styles.note}>Drawn until today. The run stops at the last day with prices.</p>
      )}
    </PlannerFold>
  );
}
