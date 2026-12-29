import { useMemo, useState } from 'react';

import { useLedgerAllocationDays, type LedgerDimension } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { format, formatFraction } from '../components/formatNumber.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { Failed } from './Failed.tsx';
import { gainMoney, money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { SinceYearStart } from './SinceYearStart.tsx';
import { StackChart } from './StackChart.tsx';

type Unit = 'share' | 'ils';
const ils = (v: number) => money(v, 'ILS');

/** Each group of the allocation by day (DH5), as a share of the day or in shekels: the last day
 *  is the table's. */
export function AllocationOverTime({
  dimension,
  label,
}: {
  dimension: LedgerDimension;
  /** The dimension's name. */
  label: string;
}) {
  const { data, error, isPending } = useLedgerAllocationDays(dimension);
  const [unit, setUnit] = useState<Unit>('share');
  const share = unit === 'share';
  const parts = useMemo(() => {
    if (data === undefined) return [];
    const all = [
      ...data.groups.map((g, k) => ({ ...g, ink: `var(--color-series-${String(k + 1)})` })),
      ...(data.rest === null ? [] : [{ ...data.rest, ink: 'var(--color-text-muted)' }]),
    ];
    if (!share) return all;
    const total = data.days.map((_, i) => all.reduce((sum, g) => sum + (g.values[i] ?? 0), 0));
    return all.map((g) => ({
      ...g,
      values: g.values.map((v, i) => ((total[i] ?? 0) > 0 ? v / (total[i] ?? 1) : 0)),
    }));
  }, [data, share]);
  if (data?.days.length === 0) return null;
  const by = label.toLowerCase();
  return (
    <section className={styles.section} aria-label="Allocation over time">
      <h2 className={styles.heading}>Allocation over time</h2>
      <div className={styles.bar}>
        <SegmentedControl
          label="Show the allocation in"
          options={[
            { value: 'share', label: 'Percent' },
            { value: 'ils', label: 'Shekels' },
          ]}
          value={unit}
          onChange={setUnit}
        />
      </div>
      <Failed error={error} />
      {isPending && <Skeleton label="Reading the allocation over time…" />}
      {data !== undefined && (
        <>
          <StackChart
            title="Allocation over time"
            label={`Allocation by ${by} over time, in ${share ? 'percent' : 'shekels'}: ${parts.map((p) => p.name).join(', ')}, to ${formatDay(data.days.at(-1) ?? '')}`}
            days={data.days}
            parts={parts}
            text={share ? formatFraction : ils}
          />
          <SinceYearStart
            label={`Since the year began, by ${by}`}
            days={data.days}
            rows={parts}
            text={share ? formatFraction : ils}
            change={
              share
                ? {
                    name: 'Change, points',
                    text: (v) => format(100 * v, 'number', { signed: true }),
                  }
                : { name: 'Change', text: (v) => gainMoney(v, 'ILS') }
            }
          />
          <p className={styles.note}>
            A price that rises moves a weight as a buy does.
            {dimension !== 'account' &&
              ' A fund’s basket, and each security’s type and sector, are today’s on every day.'}
          </p>
        </>
      )}
    </section>
  );
}
