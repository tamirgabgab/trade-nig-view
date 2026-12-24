import { useCallback, useId, useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  useDeleteAdvance,
  useLedgerAccounts,
  useLedgerTaxPapers,
  useSaveAdvance,
  type LedgerHalfYear,
  type LedgerPaperTable,
  type LedgerTaxPapers,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { csvFileName } from '../components/csv.ts';
import { CsvButton } from '../components/CsvButton.tsx';
import { format, plural } from '../components/formatNumber.ts';
import shell from '../components/ModalShell.module.css';
import { PrintSheet } from '../components/PrintSheet.tsx';
import planner from '../planner/Planner.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import {
  ABROAD_KINDS,
  COUNTRIES,
  abroadTable,
  halfText,
  money,
  papersTable,
  unitsText,
} from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { useTaxKey } from './useTaxKey.ts';

const ils = (v: number | null) => money(v, 'ILS');
type Names = ReadonlyMap<number, string>;

const LOSSES: Record<LedgerTaxPapers['losses'], string> = {
  guidance:
    'By the guidance: the losses not used yet, of these accounts and of earlier years, the oldest first',
  lenient:
    'Lenient: the losses not used yet, those of accounts with tax withheld too, as if the assessing officer approved',
  strict: 'Strict: only the losses of the same half-year',
};

const issuers = (t: LedgerPaperTable) => (t.abroad ? 'issuers abroad' : 'issuers in Israel');

/**
 * The papers of the accounts no Israeli tax is withheld in (RM3, ADR 0225): each half-year's report
 * of the sales with its advance, which the user marks as reported here, the sales by Form 1325's
 * columns and the year's income from abroad by Form 1324's lines (RM11, ADR 0247), as files or on
 * paper. An estimate to copy from: nothing is filed, sent or paid. `said`: the warnings the tab
 * already shows.
 */
export function TaxPapers({ said = [] }: { said?: string[] }) {
  const [year, setYear] = useState<number | null>(null);
  const [printing, setPrinting] = useState(false);
  const losses = useSettingsStore((s) => s.portfolio.advance_losses);
  const remind = useSettingsStore((s) => s.portfolio.advance_remind_days); // picks the first year
  const query = useLedgerTaxPapers(year, [...useTaxKey(), losses, remind]);
  const accounts = useLedgerAccounts();
  const names: Names = new Map((accounts.data ?? []).map((a) => [a.id, a.name]));
  const printed = useCallback(() => {
    setPrinting(false);
  }, []);
  const data = query.data;
  // A year that fails leaves the others to choose from.
  const [years, setYears] = useState<number[]>([]);
  if (data !== undefined && data.years !== years) setYears(data.years);
  const picker = (value: number) => (
    <label className={styles.field}>
      Tax year
      <select
        className={shell.input}
        value={value}
        onChange={(e) => {
          setYear(Number(e.target.value));
        }}
      >
        {years.map((y) => (
          <option key={y} value={y}>
            {y}
          </option>
        ))}
      </select>
    </label>
  );
  return (
    <section className={styles.section} aria-label="Tax papers" aria-busy={query.isFetching}>
      <h2 className={styles.heading}>
        Papers for accounts with no Israeli tax withheld <Badge tone="warning">Estimated</Badge>
      </h2>
      <p className={styles.note}>
        If you must file a yearly tax return, each half-year&apos;s sales are reported, with an
        advance on their gain, by 31 July and 31 January. An estimate to copy from, not the official
        form: nothing is filed, sent or paid here.
      </p>
      {query.error !== null ? (
        <>
          {year !== null && picker(year)}
          <p className={styles.error} role="alert">
            {errorText(query.error)}
          </p>
        </>
      ) : data === undefined ? (
        <p className={styles.note}>Computing…</p>
      ) : (
        <>
          <Withholding data={data} names={names} />
          <div className={styles.bar}>
            {picker(data.year)}
            {data.tables.length > 0 && (
              <CsvButton
                named
                name="Form 1325"
                table={() => papersTable(data, names)}
                file={() => csvFileName(['form-1325', String(data.year)])}
              />
            )}
            {data.abroad.lines.length > 0 && (
              <CsvButton
                named
                name="Form 1324"
                table={() => abroadTable(data)}
                file={() => csvFileName(['form-1324', String(data.year)])}
              />
            )}
            {(data.tables.length > 0 || data.abroad.lines.length > 0) && (
              <Button
                onClick={() => {
                  setPrinting(true);
                }}
              >
                Print tax papers
              </Button>
            )}
          </div>
          {data.warnings
            .filter((w) => !said.includes(w))
            .map((w) => (
              <p key={w} className={styles.warning}>
                {w}
              </p>
            ))}
          <div className={styles.halves}>
            {data.halves.map((h) => (
              <HalfYear key={`${String(data.year)}-${String(h.half)}`} year={data.year} half={h} />
            ))}
          </div>
          <Sales data={data} names={names} />
          <p className={styles.note}>{basis(data)}</p>
          <Abroad data={data} />
          {printing && (
            <PrintSheet label="Tax papers" landscape onDone={printed}>
              <h1>{data.year}: accounts with no Israeli tax withheld, by Forms 1325 and 1324</h1>
              <p>An estimate by ChartLab to copy from, not the official form.</p>
              {data.warnings.map((w) => (
                <p key={w}>{w}</p>
              ))}
              <HalfSummary data={data} />
              <Sales data={data} names={names} paper />
              <p>{basis(data)}</p>
              <Abroad data={data} paper />
            </PrintSheet>
          )}
        </>
      )}
    </section>
  );
}

/** How the advance is reckoned. */
function basis(data: LedgerTaxPapers) {
  const carried =
    data.losses !== 'strict' && data.carried_in > 0
      ? ` (${ils(data.carried_in)} carried into ${String(data.year)})`
      : '';
  return `The advance is ${format(data.rate_pct, 'percent')} of the net gain, without the surtax. ${LOSSES[data.losses]}${carried} (Settings › Tax).`;
}

/** Whose sales are here: the accounts no tax is withheld in, and what the app took by itself. */
function Withholding({ data, names }: { data: LedgerTaxPapers; names: Names }) {
  const list = (withholds: boolean, assumed: boolean) =>
    data.accounts
      .filter((a) => a.withholds === withholds && (!assumed || a.assumed))
      .map((a) => names.get(a.account_id) ?? '')
      .join(', ');
  const [open, taken, held] = [list(false, false), list(false, true), list(true, true)];
  return (
    <>
      <p className={styles.note}>
        {open === ''
          ? 'No taxed account with a sale or income from abroad is one with no tax withheld.'
          : `The sales and the income from abroad of: ${open}.`}
      </p>
      {(taken !== '' || held !== '') && (
        <p className={styles.warning}>
          Taken by the account&apos;s currency, not checked:{' '}
          {[
            taken !== '' && `no Israeli tax withheld in ${taken}`,
            held !== '' && `withheld in ${held}`,
          ]
            .filter(Boolean)
            .join('; ')}
          . To set it, choose the account above, then Fees &amp; tax.
        </p>
      )}
    </>
  );
}

/** The five amounts of a half-year's report. */
const AMOUNTS = [
  ['Proceeds', 'proceeds'],
  ['Gains', 'gains'],
  ['Losses', 'losses'],
  ['Net after losses', 'net'],
  ['Advance', 'advance'],
] as const;

function HalfYear({ year, half: h }: { year: number; half: LedgerHalfYear }) {
  const [paid, setPaid] = useState('');
  const save = useSaveAdvance();
  const remove = useDeleteAdvance();
  const id = useId();
  const at = { year, half: h.half };
  const amount = paid.trim() === '' ? null : Number(paid);
  const wrong = amount !== null && !(amount >= 0 && amount <= 1e10);
  const failed = save.error ?? remove.error;
  // Its last day is not past: days from it to the report's day are not fewer than are left.
  const running = (Date.parse(h.report_by) - Date.parse(h.end)) / 86_400_000 <= h.days_left;
  return (
    <div className={styles.half} role="group" aria-labelledby={id}>
      <h3 className={styles.heading}>
        <span id={id}>
          {halfText(h.half)} {year}
        </span>{' '}
        {h.reported && <Badge>Reported</Badge>}
        {!h.reported && running && <Badge>So far</Badge>}
      </h3>
      <p className={styles.note}>
        Report by {formatDay(h.report_by)}
        {h.report_by !== h.due && ` (the last working day before ${formatDay(h.due)})`}
        {!h.reported &&
          h.sales > 0 &&
          `: ${h.days_left < 0 ? `${plural(-h.days_left, 'day')} past` : `${plural(h.days_left, 'day')} left`}`}
      </p>
      {h.sales === 0 && <p className={styles.note}>No sale to report.</p>}
      {h.sales > 0 && (
        <>
          <dl className={styles.amounts}>
            {AMOUNTS.map(([name, key]) => (
              <div key={key}>
                <dt>{name}</dt>
                <dd>{ils(h[key])}</dd>
              </div>
            ))}
          </dl>
          {h.with_approval > 0 && (
            <p className={styles.note}>
              {ils(h.with_approval)} less if the assessing officer approves counting the losses of
              your accounts with tax withheld.
            </p>
          )}
        </>
      )}
      {h.reported ? (
        <div className={styles.bar}>
          <span>{h.paid === null ? 'No paid amount typed' : `Paid: ${ils(h.paid)}`}</span>
          <Button
            disabled={remove.isPending}
            onClick={() => {
              remove.mutate(at);
            }}
          >
            Unmark as reported
          </Button>
        </div>
      ) : (
        h.sales > 0 && (
          <form
            className={styles.bar}
            noValidate
            onSubmit={(e) => {
              e.preventDefault();
              if (!wrong) save.mutate({ ...at, paid: amount });
            }}
          >
            <label className={styles.field}>
              Advance paid (₪, optional)
              <input
                className={shell.input}
                inputMode="decimal"
                value={paid}
                aria-invalid={wrong}
                onChange={(e) => {
                  setPaid(e.target.value);
                }}
              />
            </label>
            <Button type="submit" disabled={wrong || save.isPending}>
              Mark as reported
            </Button>
          </form>
        )
      )}
      {failed !== null && (
        <p className={styles.error} role="alert">
          {errorText(failed)}
        </p>
      )}
    </div>
  );
}

/** The two half-years on paper. */
function HalfSummary({ data }: { data: LedgerTaxPapers }) {
  return (
    <table className={planner.table} aria-label="Half-years">
      <thead>
        <tr>
          <th scope="col">Half-year</th>
          {AMOUNTS.map(([name]) => (
            <th key={name} scope="col" className={styles.num}>
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {data.halves.map((h) => (
          <tr key={h.half}>
            <th scope="row">
              {halfText(h.half)}, by {formatDay(h.report_by)}
            </th>
            {AMOUNTS.map(([name, key]) => (
              <td key={name} className={styles.num}>
                {ils(h[key])}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The sales by the form's columns, a table for each form. On `paper` nothing scrolls, and a loss
 *  bought back has no mark, as the form has none. */
function Sales({
  data,
  names,
  paper = false,
}: {
  data: LedgerTaxPapers;
  names: Names;
  paper?: boolean;
}) {
  return (
    <>
      {data.tables.map((t) => {
        const title = `${halfText(t.half)} ${String(data.year)}, ${issuers(t)}`;
        return (
          <div key={title} className={styles.section}>
            <h3 className={styles.heading}>{title}</h3>
            <div className={paper ? undefined : planner.scroll}>
              <table className={planner.table} aria-label={`Form 1325: ${title}`}>
                <thead>
                  <tr>
                    <th scope="col">Security</th>
                    <th scope="col">Account</th>
                    <th scope="col" className={styles.num}>
                      Units
                    </th>
                    <th scope="col">Bought</th>
                    <th scope="col" className={styles.num}>
                      Cost (A)
                    </th>
                    <th scope="col" className={styles.num}>
                      1 + rise (B)
                    </th>
                    <th scope="col" className={styles.num}>
                      Adjusted (C)
                    </th>
                    <th scope="col">Sold</th>
                    <th scope="col" className={styles.num}>
                      Proceeds (D)
                    </th>
                    <th scope="col" className={styles.num}>
                      Gain
                    </th>
                    <th scope="col" className={styles.num}>
                      Loss
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {t.rows.map((r, i) => (
                    <tr key={i}>
                      <th scope="row" title={r.name ?? undefined}>
                        {r.symbol}
                      </th>
                      <td>{names.get(r.account_id)}</td>
                      <td className={styles.num}>{unitsText(r.units)}</td>
                      <td>{formatDay(r.buy_day)}</td>
                      <td className={styles.num}>{ils(r.cost)}</td>
                      <td className={styles.num}>{format(r.rise, 'fx')}</td>
                      <td className={styles.num}>{ils(r.adjusted)}</td>
                      <td>{formatDay(r.day)}</td>
                      <td className={styles.num}>{ils(r.proceeds)}</td>
                      <td className={styles.num}>{ils(r.gain)}</td>
                      <td className={styles.num}>
                        {!paper && r.at_risk > 0 && (
                          <>
                            <Badge
                              tone="warning"
                              title={`${ils(r.at_risk)} of it was bought again near the sale`}
                            >
                              At risk
                            </Badge>{' '}
                          </>
                        )}
                        {ils(r.loss)}
                      </td>
                    </tr>
                  ))}
                  <tr>
                    <th scope="row" colSpan={8}>
                      Together
                    </th>
                    <td className={styles.num}>{ils(t.proceeds)}</td>
                    <td className={styles.num}>{ils(t.gain)}</td>
                    <td className={styles.num}>{ils(t.loss)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        );
      })}
      {data.notes.length > 0 && (
        <ul className={styles.list}>
          {data.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
    </>
  );
}

/** The year's income from abroad by the lines of Form 1324 (RM11). */
function Abroad({ data, paper = false }: { data: LedgerTaxPapers; paper?: boolean }) {
  const { lines, income, withheld } = data.abroad;
  if (lines.length === 0) return null;
  const title = `Income from abroad, ${String(data.year)}`;
  return (
    <div className={styles.section}>
      <h3 className={styles.heading}>{title}</h3>
      <div className={paper ? undefined : planner.scroll}>
        <table className={planner.table} aria-label={`Form 1324: ${title}`}>
          <thead>
            <tr>
              <th scope="col">Income</th>
              <th scope="col">Country</th>
              <th scope="col">Securities</th>
              <th scope="col" className={styles.num}>
                Gross
              </th>
              <th scope="col" className={styles.num}>
                Loss set against it
              </th>
              <th scope="col" className={styles.num}>
                Income (field)
              </th>
              <th scope="col" className={styles.num}>
                Tax paid abroad (field)
              </th>
            </tr>
          </thead>
          <tbody>
            {lines.map((x) => (
              <tr key={`${String(x.income_field)}-${String(x.country)}`}>
                <th scope="row">{ABROAD_KINDS[x.kind]}</th>
                <td>{x.country === null ? 'Fill in' : COUNTRIES[x.country]}</td>
                <td>{x.symbols.join(', ')}</td>
                <td className={styles.num}>{ils(x.gross)}</td>
                <td className={styles.num}>{ils(x.set_off)}</td>
                <td className={styles.num}>
                  {ils(x.income)} ({x.income_field})
                </td>
                <td className={styles.num}>
                  {x.withheld === null ? 'Fill in' : ils(x.withheld)} ({x.tax_field})
                </td>
              </tr>
            ))}
            <tr>
              <th scope="row" colSpan={5}>
                Together, without the sales
              </th>
              <td className={styles.num}>{ils(income)}</td>
              <td className={styles.num}>{ils(withheld)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        The lines of Form 1324 for 2025; a dividend of an Israeli issuer is not on it. No credit is
        computed here: the tax paid abroad needs your broker&apos;s certificate. Tax by year
        estimates it, with what a year leaves for later ones. Dollars are at the Bank of
        Israel&apos;s rate of each day, not checked against the form&apos;s own conversion rules.
      </p>
    </div>
  );
}
