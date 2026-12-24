import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  useLedgerCosts,
  useSaveFundFees,
  type LedgerCosts,
  type LedgerFund,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { formatPercent, rangeProblem } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { NumberInput } from '../components/NumberInput.tsx';
import planner from '../planner/Planner.module.css';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { useTaxKey } from './useTaxKey.ts';

type Year = LedgerCosts['years'][number];

const ils = (v: number | null) => money(v, 'ILS');
/** The backend's bound: more is a slip of the point (25 for 0.25). */
const MOST = 10;

const KINDS: [string, (y: Year) => number | null][] = [
  ['Commissions', (y) => y.commissions],
  ['Conversions', (y) => y.conversions],
  ['Account fees', (y) => y.account_fees],
  ['Fees inside the funds', (y) => y.fund_fees],
  ['Management fees', (y) => y.management],
];

/** The days a column is of: a whole year, or the part of it with anything held. */
function yearText({ year, start, end }: Year) {
  if (!start.endsWith('-01-01')) return `${String(year)}, from ${formatDay(start)}`;
  return end === localToday() && !end.endsWith('-12-31') ? `${String(year)}, so far` : String(year);
}

/** A fund's yearly fee: typed over the suggestion, or emptied to go back to it. */
function Fee({ fund, onSave }: { fund: LedgerFund; onSave: (fee: number | null) => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const commit = ({ validity }: HTMLInputElement) => {
    const typed = draft ?? '';
    // Half a number ("-", "1e") reads as empty too, and is no wish to forget the fee.
    const fee = validity.badInput ? NaN : Number(typed);
    const why = rangeProblem(fee, { min: 0, max: MOST });
    setProblem(why);
    if (why !== null || draft === null) return;
    if (typed !== '' || fund.checked) onSave(typed === '' ? null : fee);
    setDraft(null);
  };
  return (
    <NumberInput
      aria-label={`Yearly fee of ${fund.symbol}`}
      unit="%"
      min={0}
      max={MOST}
      step={0.01}
      value={draft ?? fund.fee_pct ?? ''}
      problem={problem}
      onChange={(e) => {
        setDraft(e.target.value);
        setProblem(null);
      }}
      onBlur={(e) => {
        commit(e.currentTarget);
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter') commit(e.currentTarget);
        if (e.key === 'Escape') {
          // Half a number is not in the value, so React would leave its text.
          if (e.currentTarget.validity.badInput) e.currentTarget.value = '';
          setDraft(null);
          setProblem(null);
        }
      }}
    />
  );
}

function Funds({ funds }: { funds: LedgerFund[] }) {
  const save = useSaveFundFees();
  // What was typed shows until the fees are read again.
  const [edits, setEdits] = useState<Record<string, number | null>>({});
  const send = (fees: Record<string, number | null>) => {
    setEdits((now) => ({ ...now, ...fees }));
    // By the promise: a mutation's own callback is dropped when the next save begins.
    save.mutateAsync(fees).then(
      () => {
        setEdits((now) =>
          Object.fromEntries(Object.entries(now).filter(([s, fee]) => fees[s] !== fee)),
        );
      },
      () => undefined, // what was typed stays, beside the error
    );
  };
  const rows = funds.map((f): LedgerFund => {
    const typed = edits[f.symbol];
    if (typed === undefined) return f;
    return { ...f, fee_pct: typed ?? f.suggested_pct, checked: typed !== null, yearly: null };
  });
  const waiting = rows.flatMap((f) =>
    f.checked || f.fee_pct === null ? [] : [[f.symbol, f.fee_pct] as const],
  );
  const gathered = funds.find((f) => f.as_of !== null)?.as_of;
  return (
    <section className={styles.section} aria-label="Funds' yearly fees">
      <h2 className={styles.heading}>Funds&apos; yearly fees</h2>
      <p className={styles.note}>
        A fund takes its fee out of its own price, so no row of the ledger shows it.{' '}
        {gathered != null &&
          `A fee Not checked is the app's suggestion, gathered on ${formatDay(gathered)}: open its page, then confirm or correct it. `}
        Emptied, a fee goes back to the suggestion.
      </p>
      <table className={planner.table} aria-label="Funds' yearly fees">
        <thead>
          <tr>
            <th scope="col">Fund</th>
            <th scope="col">Fee a year</th>
            <th scope="col">Suggested</th>
            <th scope="col" className={styles.num}>
              A year, on what you hold today
            </th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((f) => (
            <tr key={f.symbol}>
              <th scope="row" title={f.name ?? undefined}>
                {f.symbol}
              </th>
              <td>
                <Fee
                  fund={f}
                  onSave={(fee) => {
                    send({ [f.symbol]: fee });
                  }}
                />
              </td>
              <td>
                {f.source === null || f.suggested_pct === null ? (
                  '—'
                ) : (
                  <a href={f.source} target="_blank" rel="noreferrer">
                    {formatPercent(f.suggested_pct)}, {new URL(f.source).hostname}
                  </a>
                )}
              </td>
              <td className={styles.num}>{ils(f.yearly)}</td>
              <td>
                {f.fee_pct === null ? (
                  <Badge tone="warning">Not known</Badge>
                ) : !save.isPending && edits[f.symbol] !== undefined ? (
                  <Badge tone="warning">Not saved</Badge>
                ) : f.checked ? (
                  'Checked'
                ) : (
                  <Badge tone="warning">Not checked</Badge>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {waiting.length > 0 && (
        <Button
          disabled={save.isPending}
          onClick={() => {
            send(Object.fromEntries(waiting));
          }}
        >
          Confirm all fees
        </Button>
      )}
      {save.error !== null && (
        <p className={styles.error} role="alert">
          {errorText(save.error)}
        </p>
      )}
    </section>
  );
}

/**
 * What it costs (RM8, ADR 0238): commissions, conversions, the accounts' fees and the funds', by
 * year, with the tax beside them and not in the total. `said`: the warnings the tab already shows.
 */
export function Costs({ said }: { said: string[] }) {
  const query = useLedgerCosts(useTaxKey());
  const data = query.data;
  if (query.error !== null) {
    return (
      <p className={styles.error} role="alert">
        {errorText(query.error)}
      </p>
    );
  }
  if (data === undefined || data.years.length === 0) return null;
  const unknown = data.funds.filter((f) => f.fee_pct === null).map((f) => f.symbol);
  const row = (name: string, of: (y: Year) => string) => (
    <tr key={name}>
      <th scope="row">{name}</th>
      {data.years.map((y) => (
        <td key={y.year} className={styles.num}>
          {of(y)}
        </td>
      ))}
    </tr>
  );
  return (
    <>
      <section className={styles.section} aria-label="What it costs">
        <h2 className={styles.heading}>What it costs</h2>
        {data.warnings
          .filter((w) => !said.includes(w))
          .map((w) => (
            <p key={w} className={styles.warning}>
              {w}
            </p>
          ))}
        <div className={styles.preview}>
          <table className={planner.table} aria-label="What it costs">
            <thead>
              <tr>
                <th scope="col">In ₪</th>
                {data.years.map((y) => (
                  <th key={y.year} scope="col" className={styles.num}>
                    {yearText(y)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {KINDS.map(([name, of]) => row(name, (y) => ils(of(y))))}
              {row('Total', (y) => ils(y.total))}
              {row('Of what you held', (y) =>
                y.share_pct === null ? '—' : formatPercent(y.share_pct),
              )}
              {row('Apart: tax on dividends and interest', (y) => ils(y.income_tax))}
              {row('Apart: tax on sales, estimated', (y) => ils(y.sales_tax))}
            </tbody>
          </table>
        </div>
        {unknown.length > 0 && (
          <p className={styles.warning}>
            Not in it, their fee is not known: {unknown.join(', ')}. Type it below.
          </p>
        )}
        {data.no_fee.length > 0 && (
          <p className={styles.warning}>
            Not in it, their basket has no management fee: {data.no_fee.join(', ')}. Type it in the
            account&apos;s basket.
          </p>
        )}
        <p className={styles.note}>
          Every real account. Conversions: the commissions, and what was lost against the Bank of
          Israel&apos;s rate of the day (a minus: better than it). The funds&apos; two fees are
          computed at today&apos;s fee and are in your returns already. The tax is no part of the
          total.
        </p>
      </section>
      {data.funds.length > 0 && <Funds funds={data.funds} />}
    </>
  );
}
