import { useState } from 'react';

import {
  useDeleteCarriedLoss,
  useLedgerIncome,
  useSaveCarriedLoss,
  useSaveSecurities,
  type LedgerIncome,
  type LedgerIssuer,
  type LedgerSecurity,
} from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { amountMark, format } from '../components/formatNumber.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import planner from '../planner/Planner.module.css';
import { onPhone } from '../store/onPhone.ts';
import { LOSS_NAMES, lossMode, lossesSentence } from '../store/taxSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Costs } from './Costs.tsx';
import { ExportButtons } from './ExportButtons.tsx';
import { IncomeChart } from './IncomeChart.tsx';
import { dividendsTable, expectedTable, taxYearsTable } from './ledgerTables.ts';
import { COUNTRIES, money, nearSale, unitPrice, unitsText } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { TaxPapers } from './TaxPapers.tsx';
import { TaxYear } from './TaxYear.tsx';
import { useTaxKey } from './useTaxKey.ts';
import { YearEndList } from './YearEndList.tsx';

const ils = (v: number | null | undefined) => money(v, 'ILS');

type Sums = Omit<LedgerIncome['months'][number], 'month'>;

/** The months summed by year, newest first. */
function byYear(months: LedgerIncome['months']) {
  const years = new Map<string, Sums>();
  for (const m of months) {
    const y = m.month.slice(0, 4);
    const row = years.get(y) ?? {
      gross: 0,
      withheld: 0,
      net: 0,
      interest: 0,
      interest_withheld: 0,
    };
    years.set(y, {
      gross: row.gross + m.gross,
      withheld: row.withheld + m.withheld,
      net: row.net + m.net,
      interest: row.interest + m.interest,
      interest_withheld: row.interest_withheld + m.interest_withheld,
    });
  }
  return [...years.entries()].sort((a, b) => b[0].localeCompare(a[0]));
}

/** What was received in each year or month, with the interest on cash when there is any (RM11). */
function Received({
  label,
  of,
  rows,
}: {
  label: string;
  of: string;
  rows: readonly (readonly [string, Sums])[];
}) {
  const interest = rows.some(([, r]) => r.interest !== 0);
  const taxed = rows.some(([, r]) => r.interest_withheld !== 0);
  const columns = [
    'Gross',
    'Tax withheld',
    'Net',
    ...(interest ? ['Interest, net'] : []),
    ...(taxed ? ['Tax withheld from it'] : []),
  ];
  return (
    <table className={planner.table} aria-label={label}>
      <thead>
        <tr>
          <th scope="col">{of}</th>
          {columns.map((c) => (
            <th key={c} scope="col" className={styles.num}>
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(([when, r]) => (
          <tr key={when}>
            <th scope="row">{when}</th>
            <td className={styles.num}>{ils(r.gross)}</td>
            <td className={styles.num}>{ils(r.withheld)}</td>
            <td className={styles.num}>{ils(r.net)}</td>
            {interest && <td className={styles.num}>{ils(r.interest)}</td>}
            {taxed && <td className={styles.num}>{ils(r.interest_withheld)}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * The real portfolio's income and tax by year (XY15, ADR 0194): the dividends received by year
 * and month, the ones the calendar expects on today's units, and the capital-gains tax by year,
 * estimated as the Planner sets losses off (a summary to read, not a filing), with the loss
 * carried from before the ledger. TX2: one tax year on a page, first. RM3: the papers of the sales
 * with no tax withheld. RM8: what it all costs a year, and the funds' own fees.
 */
export function IncomeTab() {
  const query = useLedgerIncome(useTaxKey());
  const data = query.data;
  return (
    <div aria-label="Income and tax">
      <Failed error={query.error} />
      {query.isLoading && <Skeleton label="Reading the income…" />}
      <Warnings of={data?.warnings} />
      {data !== undefined && (
        <>
          <TaxYear said={data.warnings} />
          <IncomeChart income={data} />
          <section className={styles.section} aria-label="Dividends received">
            <div className={styles.headingRow}>
              <h2 className={styles.heading}>Dividends received</h2>
              <div className={styles.headingTools}>
                {data.months.length > 0 && (
                  <ExportButtons
                    name="Dividends received"
                    file={['dividends-received']}
                    table={() => dividendsTable(data.months)}
                  />
                )}
              </div>
            </div>
            {data.months.length === 0 ? (
              <p className={styles.note}>No dividend in the ledger yet.</p>
            ) : (
              <>
                <Received label="Dividends by year" of="Year" rows={byYear(data.months)} />
                <details>
                  <summary className={styles.note}>By month</summary>
                  <Received
                    label="Dividends by month"
                    of="Month"
                    rows={data.months.map((m) => [m.month, m] as const).reverse()}
                  />
                </details>
              </>
            )}
          </section>
          <section className={styles.section} aria-label="Dividends expected">
            <div className={styles.headingRow}>
              <h2 className={styles.heading}>Dividends expected</h2>
              <div className={styles.headingTools}>
                {data.expected.length > 0 && (
                  <ExportButtons
                    name="Dividends expected"
                    file={['dividends-expected']}
                    table={() => expectedTable(data.expected)}
                  />
                )}
              </div>
            </div>
            {data.expected.length === 0 ? (
              <p className={styles.note}>No announced dividend for the next year.</p>
            ) : (
              <table className={planner.table} aria-label="Announced dividends">
                <thead>
                  <tr>
                    <th scope="col">Ex date</th>
                    <th scope="col">Paid</th>
                    <th scope="col">Symbol</th>
                    <th scope="col" className={styles.num}>
                      A share
                    </th>
                    <th scope="col" className={styles.num}>
                      Units
                    </th>
                    <th scope="col" className={styles.num}>
                      Amount
                    </th>
                    <th scope="col" className={styles.num}>
                      In ₪
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.expected.map((e) => (
                    <tr key={`${e.symbol}-${e.day}`}>
                      <td>{formatDay(e.day)}</td>
                      <td>{e.pay_date === null ? '—' : formatDay(e.pay_date)}</td>
                      <th scope="row">{e.symbol}</th>
                      <td className={styles.num}>{unitPrice(e.per_share, e.currency)}</td>
                      <td className={styles.num}>{unitsText(e.units)}</td>
                      <td className={styles.num}>{money(e.amount, e.currency)}</td>
                      <td className={styles.num}>{ils(e.amount_ils)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <p className={styles.note}>
              Only what the calendar knows: announced dividends (Alpaca&apos;s) that were not paid
              yet, times today&apos;s units, or those you held before an ex date that has passed.
              Nothing is guessed.
              {data.not_covered.length > 0 &&
                ` Not covered (no calendar dividends): ${data.not_covered.join(', ')}.`}
            </p>
          </section>
          <YearEndList said={data.warnings} />
          <TaxYears data={data} />
          <TaxPapers said={data.warnings} />
          <Costs said={data.warnings} />
          <Securities saved={data.securities} />
        </>
      )}
    </div>
  );
}

function TaxYears({ data }: { data: LedgerIncome }) {
  // Counted only in a year with an income in Settings › Tax.
  const surtax = data.years.some((y) => typeof y.surtax === 'number');
  const risk = data.years.some((y) => y.at_risk > 0 || y.more_without > 0);
  const advances = data.years.some((y) => y.advance_paid > 0);
  // Below half an agora is a rounding error of a dividend the losses took whole.
  const owed = data.years.some((y) => y.owed >= 0.005);
  const left = data.years.some((y) => y.foreign_left >= 0.005);
  const counted = data.bought_back !== 'exclude';
  return (
    <section className={styles.section} aria-label="Tax by year">
      <div className={styles.headingRow}>
        <h2 className={styles.heading}>
          Capital-gains tax by year <Badge tone="warning">Estimated</Badge>
        </h2>
        <div className={styles.headingTools}>
          {data.years.length > 0 && (
            <ExportButtons
              name="Tax by year"
              file={['tax-by-year']}
              table={() => taxYearsTable(data.years)}
            />
          )}
        </div>
      </div>
      {data.years.length === 0 ? (
        <p className={styles.note}>No sale, dividend or tax in the ledger yet.</p>
      ) : (
        <div className={styles.preview}>
          <table className={planner.table} aria-label="Tax years">
            <thead>
              <tr>
                <th scope="col">Year</th>
                <th scope="col" className={styles.num}>
                  Gains
                </th>
                <th scope="col" className={styles.num}>
                  Losses
                </th>
                {risk && (
                  <th scope="col" className={styles.num}>
                    {counted ? 'At risk' : 'Not counted'}
                  </th>
                )}
                <th scope="col" className={styles.num}>
                  Net
                </th>
                <th scope="col" className={styles.num}>
                  Loss carried in
                </th>
                <th scope="col" className={styles.num}>
                  Against dividends
                </th>
                <th scope="col" className={styles.num}>
                  Dividend tax back
                </th>
                <th scope="col" className={styles.num}>
                  Taxable
                </th>
                <th scope="col" className={styles.num}>
                  Estimated tax
                </th>
                {surtax && (
                  <th scope="col" className={styles.num}>
                    Surtax
                  </th>
                )}
                {owed && (
                  <th scope="col" className={styles.num}>
                    Still owed on dividends and interest
                  </th>
                )}
                <th scope="col" className={styles.num}>
                  Loss carried on
                </th>
                {left && (
                  <th scope="col" className={styles.num}>
                    Foreign tax left
                  </th>
                )}
                <th scope="col" className={styles.num}>
                  Tax rows in the ledger
                </th>
                {advances && (
                  <th scope="col" className={styles.num}>
                    Advances paid
                  </th>
                )}
                {(advances || owed) && (
                  <th scope="col" className={styles.num}>
                    Left to pay
                  </th>
                )}
              </tr>
            </thead>
            <tbody>
              {[...data.years].reverse().map((y) => (
                <tr key={y.year}>
                  <th scope="row">
                    {y.year}
                    {y.unknown > 0 && (
                      <span title="Sales with no shekel cost or rate, left out">
                        {' '}
                        ({format(y.unknown, 'count')} left out)
                      </span>
                    )}
                  </th>
                  <td className={styles.num}>{ils(y.gains)}</td>
                  <td className={styles.num}>{ils(y.losses)}</td>
                  {risk && (
                    <td className={styles.num}>
                      {ils(y.at_risk)}
                      {y.more_without > 0 && ` (${ils(y.more_without)} more tax without it)`}
                    </td>
                  )}
                  <td className={styles.num}>{ils(y.net)}</td>
                  <td className={styles.num}>{ils(y.carried_in)}</td>
                  <td className={styles.num}>{ils(y.against_dividends)}</td>
                  <td className={styles.num}>{ils(y.refund)}</td>
                  <td className={styles.num}>{ils(y.taxable)}</td>
                  <td className={styles.num}>{ils(y.tax)}</td>
                  {surtax && <td className={styles.num}>{ils(y.surtax)}</td>}
                  {owed && <td className={styles.num}>{ils(y.owed)}</td>}
                  <td className={styles.num}>{ils(y.carried_out)}</td>
                  {left && (
                    <td className={styles.num}>
                      {ils(y.foreign_left)}
                      {y.foreign_left >= 0.005 && ` (until ${y.foreign_left_until})`}
                    </td>
                  )}
                  <td className={styles.num}>{ils(y.tax_paid)}</td>
                  {advances && <td className={styles.num}>{ils(y.advance_paid)}</td>}
                  {(advances || owed) && <td className={styles.num}>{ils(y.left_to_pay)}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className={styles.note}>
        {data.tax_base === 'law'
          ? 'By the law: a shekel holding indexed by the CPI, a dollar one by the dollar.'
          : 'Nominal: the gain before any index.'}{' '}
        {lossesSentence(data.losses)}{' '}
        {surtax &&
          'The surtax is what the portfolio adds to each year’s, on top of its income in Settings › Tax; it is not in the estimated tax. '}
        {surtax &&
          data.years.some((y) => y.surtax === null) &&
          'A year with no surtax shown has no income typed for it or before it. '}
        {risk &&
          `${counted ? 'At risk' : 'Not counted'}: the part of the losses whose units were bought again ${nearSale(data.bought_back_days)}${counted ? ', which the assessing officer may refuse' : ' (Settings › Tax)'}. `}
        {owed &&
          'Still owed: Israel’s part of dividends from abroad and of interest, in accounts with no Israeli tax withheld. '}
        {left &&
          'Foreign tax left: withheld abroad on the year’s dividends, above Israel’s tax on what the losses left of them. It can be credited in the five years after, linked to the CPI, against Israel’s tax on dividends from abroad (section 205A); no later year here uses it. All the tax typed on a dollar dividend from abroad counts as foreign: if your bank’s figure holds Israel’s part too, less is left. '}
        {(advances || owed) &&
          'Left to pay takes off the tax rows and the advances: tax a bank withheld counts once it is a tax row here, and a payment goes in one of the two, not in both. A tax row counts in the year of its day, also when it paid for an earlier one. '}
        Exempt accounts are out. A summary to read, not a report to the Tax Authority.
      </p>
      <p className={styles.note}>
        Loss rules: <strong>{LOSS_NAMES[lossMode(data.losses)]}</strong>{' '}
        <Button
          data-edits=""
          onClick={() => {
            useUiStore.getState().openSettingsSection('tax');
          }}
        >
          Change tax rules
        </Button>
      </p>
      <p className={styles.note}>Not computed:</p>
      <ul className={styles.list}>
        {data.not_modelled.map((n) => (
          <li key={n}>{n}</li>
        ))}
      </ul>
      <CarriedLoss saved={data.carried_loss} />
    </section>
  );
}

const KINDS = { share: 'Share', fund: 'Fund or ETF' } as const;

/** What each security ever traded is to the tax (RM0): the app's suggestion until it is
 *  confirmed or changed here. */
function Securities({ saved }: { saved: LedgerSecurity[] }) {
  const save = useSaveSecurities();
  // The changes not read back yet: each save sends them all, so the last one decides for all.
  const [edits, setEdits] = useState<Record<string, LedgerIssuer>>({});
  const rows = saved.map((r) => ({ ...r, ...edits[r.symbol] }));
  const waiting = rows.filter((r) => !r.checked);
  const saveRow = ({ symbol, kind, country }: LedgerSecurity, change: Partial<LedgerIssuer>) => {
    const next = { ...edits, [symbol]: { kind, country, ...change } };
    setEdits(next);
    save.mutate(next, {
      onSettled: () => {
        setEdits({});
      },
    });
  };
  if (rows.length === 0) return null;
  return (
    <section className={styles.section} aria-label="Securities and their issuers">
      <h2 className={styles.heading}>Securities and their issuers</h2>
      <p className={styles.note}>
        The issuer&apos;s country decides what is from abroad, not the exchange or the currency. A
        row <strong>Not checked</strong> is the app&apos;s suggestion, and counts until you change
        it.
      </p>
      <table className={planner.table} aria-label="Securities">
        <thead>
          <tr>
            <th scope="col">Security</th>
            <th scope="col">Kind</th>
            <th scope="col">Issuer&apos;s country</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.symbol}>
              <th scope="row" title={r.name ?? undefined}>
                {r.symbol}
              </th>
              <td>
                <select
                  aria-label={`Kind of ${r.symbol}`}
                  value={r.kind}
                  disabled={onPhone()}
                  onChange={(event) => {
                    saveRow(r, { kind: event.target.value as LedgerIssuer['kind'] });
                  }}
                >
                  {Object.entries(KINDS).map(([id, name]) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
                </select>
              </td>
              <td>
                <select
                  aria-label={`Issuer's country of ${r.symbol}`}
                  value={r.country}
                  disabled={onPhone()}
                  onChange={(event) => {
                    saveRow(r, { country: event.target.value as LedgerIssuer['country'] });
                  }}
                >
                  {Object.entries(COUNTRIES).map(([id, name]) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
                </select>
              </td>
              <td>{r.checked ? 'Checked' : <Badge tone="warning">Not checked</Badge>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {waiting.length > 0 && (
        <Button
          data-edits=""
          disabled={save.isPending}
          onClick={() => {
            save.mutate(
              Object.fromEntries(
                waiting.map((r) => [r.symbol, { kind: r.kind, country: r.country }]),
              ),
            );
          }}
        >
          Confirm all
        </Button>
      )}
      <Failed error={save.error} />
    </section>
  );
}

function CarriedLoss({ saved }: { saved: LedgerIncome['carried_loss'] }) {
  const [amount, setAmount] = useState(saved === null ? '' : String(saved.amount));
  const [year, setYear] = useState(
    saved === null ? String(new Date().getFullYear()) : String(saved.year),
  );
  const save = useSaveCarriedLoss();
  const remove = useDeleteCarriedLoss();
  const value = Number(amount);
  const ready = amount.trim() !== '' && value > 0 && /^\d{4}$/.test(year.trim());
  return (
    <form
      data-edits=""
      className={styles.bar}
      aria-label="Loss carried from before the ledger"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate({ amount: value, year: Number(year) });
      }}
    >
      <label className={styles.field}>
        Loss carried from before the ledger (₪)
        <input
          className={styles.small}
          inputMode="decimal"
          data-amount={amountMark(amount)}
          value={amount}
          onChange={(e) => {
            setAmount(e.target.value);
          }}
        />
      </label>
      <label className={styles.field}>
        Enters the year
        <input
          className={styles.small}
          inputMode="numeric"
          value={year}
          onChange={(e) => {
            setYear(e.target.value);
          }}
        />
      </label>
      <Button type="submit" disabled={!ready || save.isPending}>
        Save carried loss
      </Button>
      {saved !== null && (
        <Button
          onClick={() => {
            remove.mutate(undefined, {
              onSuccess: () => {
                setAmount('');
              },
            });
          }}
        >
          Remove
        </Button>
      )}
      <Failed error={save.error ?? remove.error} />
    </form>
  );
}
