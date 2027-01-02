import { errorText } from '../api/client.ts';
import {
  useLedgerSales,
  useSaveAnswer,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerSales,
} from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { amountsIn, format, formatFraction, plural } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import planner from '../planner/Planner.module.css';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { ExportButtons } from './ExportButtons.tsx';
import { salesTable } from './ledgerTables.ts';
import { money } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { useTaxKey } from './useTaxKey.ts';

type Mean = LedgerSales['means'][number];
type Sale = LedgerSales['sales'][number];
type After = Sale['after'][number];
type Habit = LedgerSales['habits'][number];

const count = (v: number) => format(v, 'count');

const VERDICTS: Record<Habit['verdict'], string> = {
  few: 'Not enough yet to tell',
  luck: 'Cannot be told from luck',
  gains: 'Gains are sold more readily',
  losses: 'Losses are sold more readily',
};

/** What the sale's money bought, and the rest of it. */
function intoText({ into }: Sale) {
  const cash = 1 - into.reduce((s, i) => s + i.share, 0);
  const parts = into.map((i) => `${i.symbol} ${formatFraction(i.share)}`);
  if (cash >= 0.00005) parts.push(`cash ${formatFraction(cash)}`);
  return parts.join(', ');
}

function MeanRow({ mean, name, least }: { mean: Mean; name: string; least: number }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td className={styles.num}>{plural(mean.months, 'month')}</td>
      {mean.mean === null ? (
        <td colSpan={4}>
          Not enough yet: {format(mean.n, 'count')} of {format(least, 'count')} sales got there
        </td>
      ) : (
        <>
          <td className={styles.num}>{formatFraction(mean.mean)}</td>
          <td className={styles.num}>
            {mean.low === null
              ? 'None: they all overlap'
              : `${formatFraction(mean.low)} to ${formatFraction(mean.high)}`}
          </td>
          <td className={styles.num}>
            {format(mean.n, 'count')} ({format(mean.windows, 'count')} apart)
          </td>
          <td>{mean.told ? 'More than luck explains' : 'Cannot be told from luck'}</td>
        </>
      )}
    </tr>
  );
}

/** One comparison's gaps at each length, with the two returns behind each in its title. */
function Gaps({
  after,
  against,
  name,
}: {
  after: After[];
  against: 'into' | 'index';
  name: string;
}) {
  return after.map((a) => {
    const other = a[against];
    const gap = a.sold === null || other === null ? null : other - a.sold;
    return (
      <td
        key={a.months}
        className={styles.num}
        title={
          gap === null
            ? undefined
            : `What you sold: ${formatFraction(a.sold)}; ${name}: ${formatFraction(other)}`
        }
      >
        <Gain value={gap} text={formatFraction(gap)} />
      </td>
    );
  });
}

/** Whether a sale was for the reason its thesis has (RM9): asked by the form, answered here too. */
function AsWritten({ sale }: { sale: Sale }) {
  const save = useSaveAnswer();
  if (!sale.sell_when) return '—';
  const now = save.isPending ? save.variables.as_written : sale.as_written;
  return (
    <select
      aria-label={`For the reason you wrote: ${sale.symbol}, ${formatDay(sale.day)}`}
      title={amountsIn(sale.sell_when)}
      value={now == null ? '' : String(now)}
      disabled={onPhone()}
      onChange={(e) => {
        const v = e.target.value;
        const { account_id, day, symbol } = sale;
        const as_written = v === '' ? null : v === 'true';
        save.mutate(
          { account_id, day, symbol, side: 'sell', as_written },
          {
            onError: (error) => {
              useUiStore.getState().showError(errorText(error));
            },
          },
        );
      }}
    >
      <option value="">Not answered</option>
      <option value="true">Yes</option>
      <option value="false">No</option>
    </select>
  );
}

function Habits({ habits }: { habits: Habit[] }) {
  const sold = (n: number, of: number) =>
    `${format(n, 'count')} of ${format(of, 'count')}${of === 0 ? '' : ` (${formatFraction(n / of)})`}`;
  return (
    <section className={styles.section} aria-label="Gains and losses sold">
      <h2 className={styles.heading}>Are gains sold more readily than losses?</h2>
      <div className={styles.preview}>
        <table className={planner.table} aria-label="Gains and losses sold">
          <thead>
            <tr>
              <th scope="col">Sales</th>
              <th scope="col" className={styles.num}>
                Gains sold
              </th>
              <th scope="col" className={styles.num}>
                Losses sold
              </th>
              <th scope="col" className={styles.num}>
                Days with a choice
              </th>
              <th scope="col" className={styles.num}>
                Gains sold on them
              </th>
              <th scope="col" className={styles.num}>
                A random pick would sell
              </th>
              <th scope="col" className={styles.num}>
                Chance of that by luck
              </th>
              <th scope="col">So far</th>
            </tr>
          </thead>
          <tbody>
            {habits.map((h) => (
              <tr key={String(h.december)}>
                <th scope="row">{h.december ? 'All' : 'Without December'}</th>
                <td className={styles.num}>{sold(h.gains_sold, h.gains)}</td>
                <td className={styles.num}>{sold(h.losses_sold, h.losses)}</td>
                <td className={styles.num}>{format(h.days, 'count')}</td>
                <td className={styles.num}>{format(h.picked, 'count')}</td>
                <td className={styles.num}>{format(h.expected, 'number')}</td>
                <td className={styles.num}>{formatFraction(h.chance)}</td>
                <td>{VERDICTS[h.verdict]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        On each day of a sale, every holding of that account is a gain or a loss against its average
        cost. The second row leaves December out, when losses are sold for the tax. A random pick:
        as many of the same holdings, picked blindly. Selling the gains and keeping the losses is a
        common habit, and it moves tax forward.
      </p>
    </section>
  );
}

/**
 * After each sale (RM8, ADR 0238): every sale of the ledger, 1, 3, 6 and 12 months on, against what
 * its money bought and against the index, the means with what luck explains, and whether gains are
 * sold more readily than losses. A look back; no Claude tool reads it.
 */
export function PastSales({
  account,
  accounts,
  currency,
  index: asked,
}: {
  account: number | null;
  accounts: readonly LedgerAccount[];
  currency: LedgerCurrency;
  index: string;
}) {
  const query = useLedgerSales(
    { account_id: account ?? undefined, currency, index: asked },
    useTaxKey(),
  );
  const data = query.data;
  if (query.error !== null) {
    return <Failed error={query.error} />;
  }
  if (data === undefined) return <p className={styles.note}>Reading the sales…</p>;
  const index = data.index ?? 'the index';
  const months = data.sales[0]?.after.map((a) => a.months) ?? [];
  const written = data.sales.filter((s) => s.sell_when);
  const said = (yes: boolean) => count(written.filter((s) => s.as_written === yes).length);
  const named = account === null && new Set(data.sales.map((s) => s.account_id)).size > 1;
  return (
    <>
      <section className={styles.section} aria-label="After each sale">
        <div className={styles.headingRow}>
          <h2 className={styles.heading}>After each sale</h2>
          <div className={styles.headingTools}>
            {data.sales.length > 0 && (
              <ExportButtons
                name="Each sale"
                file={['sales']}
                table={() =>
                  salesTable(
                    data.sales,
                    currency,
                    (id) => accounts.find((a) => a.id === id)?.name ?? '',
                    intoText,
                  )
                }
              />
            )}
          </div>
        </div>
        {data.sales.length === 0 ? (
          <p className={styles.note}>No sale in the ledger yet.</p>
        ) : (
          <>
            <p className={styles.note}>
              Every sale since the ledger began, whatever the period above: what its money made
              after it, less what the symbol you sold made. A plus: selling paid. Its money is what
              the same account bought up to 30 days after it, and cash for the rest.
            </p>
            <Warnings of={data.warnings} />
            <table className={planner.table} aria-label="The sales together">
              <thead>
                <tr>
                  <th scope="col">Instead of what you sold</th>
                  <th scope="col" className={styles.num}>
                    After
                  </th>
                  <th scope="col" className={styles.num}>
                    On average
                  </th>
                  <th scope="col" className={styles.num}>
                    95% range
                  </th>
                  <th scope="col" className={styles.num}>
                    Sales
                  </th>
                  <th scope="col">So far</th>
                </tr>
              </thead>
              <tbody>
                {(['into', 'index'] as const).flatMap((against) =>
                  data.means
                    .filter((m) => m.against === against)
                    .map((m) => (
                      <MeanRow
                        key={`${against}-${String(m.months)}`}
                        mean={m}
                        name={against === 'into' ? 'What you bought' : index}
                        least={data.min_sales}
                      />
                    )),
                )}
              </tbody>
            </table>
            <p className={styles.note}>
              Apart: how many of the sales have months of their own. Sales close in time say nearly
              the same thing, so the range counts them as less. A sale whose money went back into
              the same symbol is left out here.
            </p>
            {written.length > 0 && (
              <p className={styles.note}>
                Sold for the reason you had written: {said(true)} yes, {said(false)} no,{' '}
                {count(written.filter((s) => s.as_written === null).length)} not answered.
              </p>
            )}
            <div className={styles.preview}>
              <table className={planner.table} aria-label="Each sale">
                <thead>
                  <tr>
                    <th scope="col" rowSpan={2}>
                      Sold
                    </th>
                    {named && (
                      <th scope="col" rowSpan={2}>
                        Account
                      </th>
                    )}
                    <th scope="col" rowSpan={2} className={styles.num}>
                      For
                    </th>
                    <th scope="col" rowSpan={2}>
                      Its money went to
                    </th>
                    <th scope="col" rowSpan={2} className={styles.num}>
                      Commission
                    </th>
                    <th scope="col" rowSpan={2} className={styles.num}>
                      Estimated tax
                    </th>
                    {written.length > 0 && (
                      <th scope="col" rowSpan={2}>
                        For the reason you wrote
                      </th>
                    )}
                    <th scope="colgroup" colSpan={months.length}>
                      Against what you bought
                    </th>
                    <th scope="colgroup" colSpan={months.length}>
                      Against {index}
                    </th>
                  </tr>
                  <tr>
                    {['into', 'index'].flatMap((against) =>
                      months.map((m) => (
                        <th key={`${against}-${String(m)}`} scope="col" className={styles.num}>
                          {plural(m, 'month')}
                        </th>
                      )),
                    )}
                  </tr>
                </thead>
                <tbody>
                  {data.sales.map((s) => (
                    <tr key={`${String(s.account_id)}-${s.symbol}-${s.day}`}>
                      <th scope="row">
                        {s.symbol}, {formatDay(s.day)}
                      </th>
                      {named && <td>{accounts.find((a) => a.id === s.account_id)?.name ?? '—'}</td>}
                      <td className={styles.num}>{money(s.amount, currency)}</td>
                      <td>
                        {intoText(s)}
                        {s.back && ' (bought back)'}
                      </td>
                      <td className={styles.num}>{money(s.fee, currency)}</td>
                      <td className={styles.num}>{money(s.tax, currency)}</td>
                      {written.length > 0 && (
                        <td>
                          <AsWritten sale={s} />
                        </td>
                      )}
                      <Gaps after={s.after} against="into" name="what you bought" />
                      <Gaps after={s.after} against="index" name={index} />
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className={styles.note}>
              Before tax and commissions, from close to close with the dividends in: what the sale
              itself cost is beside it. The tax is what it added to its year&apos;s estimate when it
              was made; a minus took tax off. —: too early, no price, or {index} itself was sold.
            </p>
          </>
        )}
      </section>
      {data.sales.length > 0 && <Habits habits={data.habits} />}
    </>
  );
}
