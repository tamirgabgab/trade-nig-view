import type { LedgerCurrency } from '../api/ledger.ts';
import { WaterfallChart } from '../planner/WaterfallChart.tsx';
import type { WaterfallRow } from '../planner/plannerCharts.ts';
import { gainMoney, money } from './ledgerView.ts';
import { wayRows, type Way } from './wayRows.ts';
import styles from './Portfolio.module.css';

/** From the money put in to the value and to what is left of it after tax, a step a cause. */
export function ValueWay({
  way,
  currency,
  start,
  alone,
}: {
  way: Way;
  currency: LedgerCurrency;
  /** The period's first day. */
  start: string;
  /** One account's, and not every real account's together. */
  alone: boolean;
}) {
  const rows = wayRows(way, start);
  const amount = (r: WaterfallRow) =>
    (r.total === true ? money : gainMoney)(r.amounts[0] ?? 0, currency);
  return (
    <section className={styles.section} aria-label="Where the value comes from">
      <h2 className={styles.heading}>Where the value comes from</h2>
      <WaterfallChart
        rows={rows}
        names={['Portfolio']}
        title="Where the value comes from"
        label={rows.map((r) => `${r.label} ${amount(r)}`).join(', ')}
        money={(v) => money(v, currency)}
        signedMoney={(v) => gainMoney(v, currency)}
        written
      />
      <p className={styles.note}>
        The profit of the table below by its causes; the steps add up to the value. Put in: deposits
        less withdrawals. Fees: every commission, what conversions lost against the Bank of
        Israel&apos;s rate, and the accounts&apos; fees. Tax paid: withheld from dividends and
        interest, and the tax rows of the ledger. A fund&apos;s own fees are inside its price.{' '}
        {alone
          ? 'The tax of selling everything is shown for every real account together: the tax of one account depends on the losses of the others.'
          : way.sale_tax == null
            ? 'The tax of selling everything is not computed without the dollar’s rate.'
            : way.sale_tax === 0
              ? 'Selling everything today would add no tax.'
              : 'The tax if all were sold today is worked out as on Net worth, without a transaction typed ahead: an estimate on top of this year’s sales, not tax advice.'}
      </p>
    </section>
  );
}
