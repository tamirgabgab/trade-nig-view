import type {
  LedgerAccount,
  LedgerCurrency,
  LedgerGoals,
  LedgerMonthReport,
  LedgerNetWorth,
} from '../api/ledger.ts';
import { datesIn, formatDay } from '../components/calendar.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import { format, formatFraction, plural } from '../components/formatNumber.ts';
import { localToday, monthName } from '../components/lessonsView.ts';
import paper from '../components/PrintReport.module.css';
import { PrintSheet } from '../components/PrintSheet.tsx';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import planner from '../planner/Planner.module.css';
import type { ReportPart } from '../store/portfolioSettings.ts';
import { causeName, gainMoney, KIND_LABELS, money, unitPrice, unitsText } from './ledgerView.ts';
import { fit, GOALS, linesOf, WARNINGS } from './reportRows.ts';
import styles from './Portfolio.module.css';
import { GROUPS, totalOn } from './worthView.ts';

const signed = (v: number | null) => format(v, 'fraction', { signed: true });

/** A figure's name and its value. */
function Pairs({ label, rows }: { label: string; rows: readonly (readonly [string, string])[] }) {
  return (
    <dl className={styles.amounts} aria-label={label}>
      {rows.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Table({
  label,
  text = 1,
  head,
  rows,
}: {
  label: string;
  /** How many of the first columns are words. */
  text?: number;
  head: readonly string[];
  rows: readonly (readonly string[])[];
}) {
  const num = (i: number) => (i < text ? undefined : styles.num);
  return (
    <table className={`${planner.table} ${paper.long}`} aria-label={label}>
      <thead>
        <tr>
          {head.map((h, i) => (
            <th key={h} scope="col" className={num(i)}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((cells, r) => (
          <tr key={r}>
            {cells.map((c, i) => (
              <td key={i} className={num(i)}>
                {c}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * A month of the real portfolio on up to three A4 pages (DH8, ADR 0298): the summary and the
 * chart, the net worth and the goals, then each holding at its end and the month's transactions
 * (cut by `fit`, which says how many more there are). The numbers are the tabs' own.
 */
export function MonthReport({
  month,
  data,
  parts,
  account,
  accounts,
  currency,
  worth,
  notes,
  goals,
  onDone,
}: {
  month: string;
  data: LedgerMonthReport;
  parts: readonly ReportPart[];
  account: LedgerAccount | null;
  accounts: readonly LedgerAccount[];
  currency: LedgerCurrency;
  worth: LedgerNetWorth | undefined;
  /** What is in the net worth and what is not: the apartment, the employer's shares. */
  notes: readonly string[];
  goals: LedgerGoals | undefined;
  onDone: () => void;
}) {
  const zone = useDisplayTimeZone();
  const { way } = data;
  const cash = (v: number | null) => money(v, currency);
  const gain = (v: number | null) => gainMoney(v, currency);
  const has = (part: ReportPart) => parts.includes(part);
  const until = data.over ? `on ${formatDay(data.end)}` : `today, ${formatDay(data.end)}`;

  const at = worth === undefined ? -1 : worth.days.findLastIndex((d) => d <= data.end);
  const before = worth === undefined ? -1 : worth.days.findLastIndex((d) => d < data.start);
  // Before the first day of the portfolio nothing here has a value: only the portfolio had none.
  const others = worth?.parts.some((p) => p.group !== 'portfolio') === true;
  const worthRows: (readonly [string, number | null, number])[] =
    has('worth') && worth !== undefined && at >= 0
      ? [
          ...worth.parts
            .filter((p) => (p.values[at] ?? 0) !== 0 || (p.values[before] ?? 0) !== 0)
            .map(
              (p) =>
                [
                  GROUPS[p.group].name,
                  before < 0 ? (p.group === 'portfolio' ? 0 : null) : (p.values[before] ?? 0),
                  p.values[at] ?? 0,
                ] as const,
            ),
          [
            'Net worth',
            before < 0 ? (others ? null : 0) : totalOn(worth, before),
            totalOn(worth, at),
          ],
        ]
      : [];
  const goalRows = has('goals') ? (goals?.goals ?? []) : [];
  const lines = has('holdings') ? data.lines : [];
  const rows = has('transactions') ? data.transactions : [];
  // The net worth's own too: a part it could not count is not in its total.
  const all = [...new Set([...data.warnings, ...(has('worth') ? (worth?.warnings ?? []) : [])])];
  const warnings = all.slice(0, WARNINGS).map(datesIn);
  const unsaid = all.length - warnings.length;
  const shown = fit(
    lines.length,
    rows.length,
    worthRows.length + Math.min(goalRows.length, GOALS) + warnings.length,
  );
  const names = new Map(accounts.map((a) => [a.id, a.name]));

  return (
    <PrintSheet label="Monthly report" onDone={onDone}>
      <header className={paper.head}>
        <h1>
          {monthName(month)}
          {data.over ? '' : ' (until today)'} ·{' '}
          {account === null ? 'every real account' : account.name}
        </h1>
        <p>
          {formatDay(data.start)} to {formatDay(data.end)}, in {currency}. Printed on{' '}
          {formatDay(localToday())}.
        </p>
      </header>
      {way !== null && has('summary') && (
        <div className={paper.columns}>
          <Pairs
            label="Summary"
            rows={[
              ['Value before the month', cash(way.start)],
              [`Value ${until}`, cash(way.value)],
              ['Put in, less taken out', gain(way.put_in)],
              ['Made', gain(data.profit)],
              ['Return (time-weighted)', signed(data.ret ?? null)],
              ...(data.benchmark == null
                ? []
                : [[data.benchmark, signed(data.benchmark_ret ?? null)] as const]),
            ]}
          />
          <Pairs
            label="What made it"
            rows={[
              ['Prices', gain(way.prices)],
              ...(way.dollar === null ? [] : [['The dollar’s move', gain(way.dollar)] as const]),
              ['Dividends, before tax', gain(way.dividends)],
              ['Interest, before tax', gain(way.interest)],
              ['Fees and conversions', gain(way.fees)],
              ['Tax paid', gain(way.tax)],
              ['Made', gain(data.profit)],
            ]}
          />
        </div>
      )}
      {way !== null && has('chart') && (
        <EquityChart
          time={data.days}
          equity={data.value}
          held={data.put}
          split={null}
          capital={data.put[0] ?? 1}
          height={190}
          zone={zone}
          label={`Value (${currency})`}
          heldLabel="Before the month, and what was put in"
          subject="portfolio"
          title="Value"
          drawdown={false}
          controls={false}
        />
      )}
      {worthRows.length > 0 && (
        <section className={paper.flow}>
          <h2>Net worth (₪)</h2>
          {notes.length > 0 && <p>{notes.join(' ')}</p>}
          <Table
            label="Net worth"
            head={['', 'Before the month', data.over ? 'At its end' : 'Today', 'Change']}
            rows={worthRows.map(([name, was, now]) => [
              name,
              money(was, 'ILS'),
              money(now, 'ILS'),
              gainMoney(was === null ? null : now - was, 'ILS'),
            ])}
          />
        </section>
      )}
      {goalRows.length > 0 && (
        <section className={paper.flow}>
          <h2>Goals, as they stand on {formatDay(localToday())}</h2>
          <Table
            label="Goals"
            text={2}
            head={['Goal', 'By', 'Amount', 'Serves it now', 'Odds by history', 'Cautious odds']}
            rows={goalRows
              .slice(0, GOALS)
              .map((g) => [
                g.name,
                formatDay(g.day),
                money(g.amount, 'ILS'),
                money(g.value, 'ILS'),
                g.outlook === null ? 'Not computed' : formatFraction(g.outlook.history.reached),
                g.outlook === null ? '' : formatFraction(g.outlook.cautious.reached),
              ])}
          />
          {goalRows.length > GOALS && (
            <p>And {plural(goalRows.length - GOALS, 'more goal')}, in Portfolio › Goals.</p>
          )}
        </section>
      )}
      {lines.length > 0 && (
        <section className={paper.flow}>
          <h2>Holdings {until}, and what each made</h2>
          <Table
            label="Holdings"
            head={[
              'Holding',
              'Value',
              'Weight',
              ...(currency === 'ILS' ? ['Price', 'Dollar'] : []),
              'Dividends',
              'Commissions',
              'Made',
            ]}
            rows={linesOf(lines, shown.holdings).map((c) => [
              causeName(c, accounts),
              cash(c.value),
              way !== null && way.value > 0 ? format(c.value / way.value, 'fraction') : '',
              ...(currency === 'ILS' ? [gain(c.price), gain(c.dollar)] : []),
              gain(c.dividends),
              gain(c.fees),
              gain(c.total),
            ])}
          />
          {shown.holdings < lines.length && (
            <p>
              And {plural(lines.length - shown.holdings, 'smaller one')}, in Portfolio › Decisions.
            </p>
          )}
        </section>
      )}
      {has('transactions') && (
        <section className={paper.flow}>
          <h2>Transactions</h2>
          {rows.length === 0 ? (
            <p>None in the month.</p>
          ) : (
            <Table
              label="Transactions"
              text={4}
              head={['Date', 'Account', 'Kind', 'Symbol', 'Units', 'Price', 'Amount', 'Fee', 'Tax']}
              rows={rows
                .slice(0, shown.transactions)
                .map((t) => [
                  formatDay(t.day),
                  names.get(t.account_id) ?? '',
                  KIND_LABELS[t.kind],
                  t.symbol ?? '',
                  t.kind === 'split'
                    ? `×${format(t.ratio, 'ratio')}`
                    : t.units === null
                      ? ''
                      : unitsText(t.units),
                  t.price === null ? '' : unitPrice(t.price, t.currency),
                  `${money(t.amount, t.currency)}${t.kind === 'fx' && t.to_currency !== null ? ` → ${money(t.to_amount, t.to_currency)}` : ''}`,
                  t.fee === 0 ? '' : money(t.fee, t.currency),
                  t.tax === 0 ? '' : money(t.tax, t.currency),
                ])}
            />
          )}
          {shown.transactions < rows.length && (
            <p>
              And {plural(rows.length - shown.transactions, 'later transaction')}, in Portfolio ›
              Holdings.
            </p>
          )}
        </section>
      )}
      {way === null && <p>Nothing was held or put in by {formatDay(data.end)}.</p>}
      <footer className={paper.foot}>
        {warnings.length > 0 && (
          <p>
            Not known then, or not sure: {warnings.join('; ')}
            {unsaid > 0 && `; and ${plural(unsaid, 'more warning')}, in Portfolio › Performance`}.
          </p>
        )}
        ChartLab · from the ledger you typed or imported, at the closes; not a bank’s or a broker’s
        statement.
      </footer>
    </PrintSheet>
  );
}
