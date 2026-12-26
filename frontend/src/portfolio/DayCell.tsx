import type { Address, Fact } from '../api/explain.ts';
import { direction, format, inColor } from '../components/formatNumber.ts';
import { Explained } from '../explain/Explained.tsx';
import { dayPercent, gainMoney } from './ledgerView.ts';

/** A day's change with its percent, "+₪55.88 (+0.42%)", each with where it comes from (WV8);
 *  null: no session to count. */
export function DayCell({
  day,
  of,
  percent,
}: {
  day: { amount: number; base: number } | null;
  of: Address | Fact;
  percent: Address | Fact;
}) {
  if (day === null) return '—';
  const pct = dayPercent(day);
  return (
    <span data-dir={direction(day.amount)}>
      <Explained of={of} value={day.amount}>
        {inColor(gainMoney(day.amount, 'ILS'))}
      </Explained>{' '}
      (
      <Explained of={percent} value={pct}>
        {inColor(format(pct, 'percent', { signed: true }))}
      </Explained>
      )
    </span>
  );
}
