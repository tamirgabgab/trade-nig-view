import type { HindsightAction } from '../../api/hindsight.ts';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import { shekels } from '../plannerFormat.ts';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import { HindsightGain } from './HindsightGain.tsx';
import { HindsightNames } from './HindsightName.tsx';
import { what } from './hindsightRows.ts';

const COLUMNS: PlannerColumn<HindsightAction>[] = [
  ['Date', (a) => formatDay(a.date)],
  ['What', what, (rows) => `${format(rows.length, 'count')} rows`],
  ['Stock', (a) => <HindsightNames names={a.symbols} />],
  ['Amount', (a) => shekels(a.amount)],
  ['Net profit', (a) => (a.profit == null ? '' : <HindsightGain value={a.profit} />)],
];

/** The purchases and the sales of an answer beside the run's own, in short. */
export function HindsightTrades({
  label,
  actions,
}: {
  label: string;
  actions: readonly HindsightAction[];
}) {
  return (
    <PlannerTable
      label={label}
      columns={COLUMNS}
      rows={actions.filter((a) => a.kind === 'buy' || a.kind === 'sell')}
      scroll
      dayOf={(a) => a.date}
    />
  );
}
