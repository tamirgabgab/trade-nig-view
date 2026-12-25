import { useState } from 'react';

import {
  useLedgerDecisions,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerDecisions,
} from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { DateField } from '../components/DateField.tsx';
import panel from '../components/ForecastPanel.module.css';
import { format, formatFraction } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { localToday } from '../components/lessonsView.ts';
import { RollingChart, type RollingLine } from '../components/RollingChart.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import planner from '../planner/Planner.module.css';
import { CURRENCIES, gainMoney, money, sign } from './ledgerView.ts';
import { NotComputed } from './NotComputed.tsx';
import { MyRules } from './MyRules.tsx';
import { PastSales } from './PastSales.tsx';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { ValueWay } from './ValueWay.tsx';
import { useTaxKey } from './useTaxKey.ts';

type Period = 'all' | 'ytd' | 'year';
type Evidence = LedgerDecisions['evidence_untouched'];
type Contribution = LedgerDecisions['contributions'][number];

const DEFAULT_INDEX = 'SPY';
/** Years past which a number says no more than "never in practice". */
const MOST_YEARS = 100;

/** The same money in the index, left untouched, and both after tax. */
function SameMoney({
  data,
  currency,
  start,
}: {
  data: LedgerDecisions;
  currency: LedgerCurrency;
  start: string;
}) {
  const { to_index: index, to_untouched: untouched, after_tax: after } = data;
  const name = data.index ?? 'Index';
  const rows = [
    { name, same: index, missing: 'Not computed' },
    {
      name: `Left untouched since ${formatDay(start)}`,
      same: untouched,
      missing: 'Not computed: no securities were held before it. The years below have it.',
    },
    ...(after == null
      ? []
      : [
          {
            name: `${name}, all sold today, after tax`,
            same: { ...after, per_one: null, yearly: null, ran_out: null },
            missing: '',
          },
        ]),
  ];
  const lines: RollingLine[] = [
    { label: `than ${data.index ?? 'the index'}`, values: data.ahead_index, look: 'strategy' },
    { label: 'than untouched', values: data.ahead_untouched, look: 'held' },
  ];
  const drawn = lines.filter((l) => l.values.length > 0);
  return (
    <section className={styles.section} aria-label="The same money elsewhere">
      <h2 className={styles.heading}>The same money elsewhere</h2>
      <p className={styles.note}>
        Every deposit and withdrawal of yours, on its day, made in the index instead, and in your
        own portfolio as it was the day before {formatDay(start)}, with nothing bought or sold
        since. Neither pays a commission. A minus: you are behind.
      </p>
      <table className={planner.table} aria-label="The same money elsewhere">
        <thead>
          <tr>
            <th scope="col">Compared with</th>
            <th scope="col" className={styles.num}>
              You have
            </th>
            <th scope="col" className={styles.num}>
              There you would have
            </th>
            <th scope="col" className={styles.num}>
              You are ahead by
            </th>
            <th scope="col" className={styles.num}>
              For each {sign(currency)}1 there
            </th>
            <th scope="col" className={styles.num}>
              A year
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ name, same, missing }) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              {same == null ? (
                <td colSpan={5}>{missing}</td>
              ) : (
                <>
                  <td className={styles.num}>{money(same.mine, currency)}</td>
                  <td className={styles.num}>{money(same.theirs, currency)}</td>
                  <td className={styles.num}>
                    <Gain value={same.ahead} text={gainMoney(same.ahead, currency)} />
                  </td>
                  <td className={styles.num}>{money(same.per_one, currency)}</td>
                  <td className={styles.num}>
                    <Gain value={same.yearly} text={formatFraction(same.yearly)} />
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.map(
        ({ name, same }) =>
          same?.ran_out != null && (
            <p key={name} className={styles.warning}>
              {name}: from {formatDay(same.ran_out)} more had been taken out (withdrawals, account
              fees) than there was, so it goes on below zero.
            </p>
          ),
      )}
      <p className={styles.note}>
        A year: how much more (or less) a year your money made than there, its timing in; for more
        than a year. {data.has_funds && 'Left untouched is of the accounts of securities alone. '}
        {after != null &&
          `After tax: an estimate, not tax advice. Yours is less ${money(after.my_tax, currency)} of tax, of every year and what the bank already took added back; the index's, less ${money(after.their_tax, currency)}.`}
      </p>
      {after != null && <NotComputed items={data.not_modelled} />}
      {drawn.length > 0 && (
        <RollingChart
          title={`You are ahead by (${currency})`}
          days={data.days}
          lines={drawn}
          reference={0}
          tick={(v) => money(v, currency)}
        />
      )}
    </section>
  );
}

function EvidenceRow({ name, evidence }: { name: string; evidence: Evidence }) {
  const { months, gap, low, high, tracking, years, told } = evidence;
  return (
    <tr>
      <th scope="row">{name}</th>
      <td className={styles.num}>{format(months, 'count')}</td>
      {gap === null ? (
        <td colSpan={5}>Not enough yet: 12 full months are needed for a yearly number</td>
      ) : (
        <>
          <td className={styles.num}>{formatFraction(gap)}</td>
          <td className={styles.num}>
            {formatFraction(low)} to {formatFraction(high)}
          </td>
          <td className={styles.num}>{formatFraction(tracking)}</td>
          <td className={styles.num}>
            {years === null || years > MOST_YEARS ? 'Over 100' : format(Math.ceil(years), 'count')}
          </td>
          <td>{told ? 'More than luck explains' : 'Cannot be told from luck'}</td>
        </>
      )}
    </tr>
  );
}

const nameOf = (c: Contribution, accounts: readonly LedgerAccount[]) => {
  if (c.kind === 'holding') return c.name;
  if (c.kind === 'cash') return 'Cash, conversions and interest';
  if (c.kind === 'costs') return 'Account fees and taxes';
  return accounts.find((a) => a.id === c.account_id)?.name ?? 'Fund';
};

/** What each holding made of the period's profit. */
function Contributions({
  data,
  currency,
  accounts,
}: {
  data: LedgerDecisions;
  currency: LedgerCurrency;
  accounts: readonly LedgerAccount[];
}) {
  const shekels = currency === 'ILS';
  const sum = (of: (c: Contribution) => number | null) =>
    data.contributions.reduce((s, c) => s + (of(c) ?? 0), 0);
  return (
    <section className={styles.section} aria-label="What made the profit">
      <h2 className={styles.heading}>What made the profit</h2>
      <table className={planner.table} aria-label="What made the profit">
        <thead>
          <tr>
            <th scope="col">From</th>
            <th scope="col" className={styles.num}>
              Value now
            </th>
            {shekels && (
              <>
                <th scope="col" className={styles.num}>
                  Price
                </th>
                <th scope="col" className={styles.num}>
                  Dollar
                </th>
              </>
            )}
            <th scope="col" className={styles.num}>
              Dividends after tax
            </th>
            <th scope="col" className={styles.num}>
              Costs
            </th>
            <th scope="col" className={styles.num}>
              Total
            </th>
          </tr>
        </thead>
        <tbody>
          {data.contributions.map((c) => (
            <tr key={`${c.kind}-${c.name}-${String(c.account_id)}`}>
              <th scope="row">{nameOf(c, accounts)}</th>
              <td className={styles.num}>{money(c.value, currency)}</td>
              {shekels && (
                <>
                  <td className={styles.num}>
                    <Gain value={c.price} text={gainMoney(c.price, currency)} />
                  </td>
                  <td className={styles.num}>
                    <Gain value={c.dollar} text={gainMoney(c.dollar, currency)} />
                  </td>
                </>
              )}
              <td className={styles.num}>{money(c.dividends, currency)}</td>
              <td className={styles.num}>{money(c.fees, currency)}</td>
              <td className={styles.num}>
                <Gain value={c.total} text={gainMoney(c.total, currency)} />
              </td>
            </tr>
          ))}
          <tr>
            <th scope="row">The period&apos;s profit</th>
            <td className={styles.num}>
              {money(
                sum((c) => c.value),
                currency,
              )}
            </td>
            {shekels && (
              <>
                <td className={styles.num}>
                  <Gain
                    value={sum((c) => c.price)}
                    text={gainMoney(
                      sum((c) => c.price),
                      currency,
                    )}
                  />
                </td>
                <td className={styles.num}>
                  <Gain
                    value={sum((c) => c.dollar)}
                    text={gainMoney(
                      sum((c) => c.dollar),
                      currency,
                    )}
                  />
                </td>
              </>
            )}
            <td className={styles.num}>
              {money(
                sum((c) => c.dividends),
                currency,
              )}
            </td>
            <td className={styles.num}>
              {money(
                sum((c) => c.fees),
                currency,
              )}
            </td>
            <td className={styles.num}>
              <Gain value={data.profit} text={gainMoney(data.profit, currency)} />
            </td>
          </tr>
        </tbody>
      </table>
      <p className={styles.note}>
        The same profit as the Performance tab&apos;s. Cash, conversions and interest: the
        dollar&apos;s move on dollars in cash, what a conversion lost against the Bank of
        Israel&apos;s rate, and the interest received.
      </p>
    </section>
  );
}

function Years({ data, currency }: { data: LedgerDecisions; currency: LedgerCurrency }) {
  return (
    <section className={styles.section} aria-label="Year by year">
      <h2 className={styles.heading}>Year by year</h2>
      <table className={planner.table} aria-label="Year by year">
        <thead>
          <tr>
            <th scope="col">Year</th>
            <th scope="col" className={styles.num}>
              Your return
            </th>
            <th scope="col" className={styles.num}>
              {data.index ?? 'Index'}
            </th>
            <th scope="col" className={styles.num}>
              Ahead of {data.index ?? 'the index'}
            </th>
            <th scope="col" className={styles.num}>
              Ahead of untouched
            </th>
          </tr>
        </thead>
        <tbody>
          {data.years.map((y) => (
            <tr key={y.year}>
              <th scope="row">{y.year}</th>
              <td className={styles.num}>
                <Gain value={y.mine} text={formatFraction(y.mine)} />
              </td>
              <td className={styles.num}>
                <Gain value={y.index} text={formatFraction(y.index)} />
              </td>
              <td className={styles.num}>
                <Gain value={y.ahead_index} text={gainMoney(y.ahead_index, currency)} />
              </td>
              <td className={styles.num}>
                <Gain value={y.ahead_untouched} text={gainMoney(y.ahead_untouched, currency)} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.note}>
        Each year starts again from what was held on its first day, so the years do not add up to
        the period. The returns are time-weighted; the first and the last year are of their own days
        only.
      </p>
    </section>
  );
}

/**
 * Did the decisions add value (RM7, ADR 0234): the same money in an index and in the portfolio left
 * untouched, both after tax, whether the gap can be told from luck, what followed each sale (RM8),
 * the way from the money put in to the value (WV5), what made the profit, and every calendar year. An account, or every real one; no Claude tool reads it.
 */
export function DecisionsTab({
  account,
  accounts,
}: {
  account: number | null;
  accounts: readonly LedgerAccount[];
}) {
  const [currency, setCurrency] = useState<LedgerCurrency>('ILS');
  const [period, setPeriod] = useState<Period>('all');
  const [from, setFrom] = useState('');
  const [index, setIndex] = useState(DEFAULT_INDEX);
  const [typed, setTyped] = useState(DEFAULT_INDEX);
  const [taxed, setTaxed] = useState(true);
  const [funds, setFunds] = useState(true);
  const query = useLedgerDecisions(
    {
      account_id: account ?? undefined,
      currency,
      index,
      dividend_tax: taxed,
      funds,
      period,
      start: from === '' ? undefined : from,
    },
    useTaxKey(),
  );
  const data = query.data;
  const commit = () => {
    const symbol = typed.trim().toUpperCase() || DEFAULT_INDEX;
    setTyped(symbol);
    setIndex(symbol);
  };
  const start = data?.days[0];

  return (
    <div aria-label="Decisions">
      <div className={styles.bar}>
        <SegmentedControl
          label="Currency"
          options={CURRENCIES.map((c) => ({ value: c, label: c }))}
          value={currency}
          onChange={setCurrency}
        />
        <SegmentedControl
          label="Period"
          options={[
            { value: 'all', label: 'Since start' },
            { value: 'ytd', label: 'Year to date' },
            { value: 'year', label: '1 year' },
          ]}
          // A day of the user's own: no period is chosen, and each can be.
          value={from === '' ? period : ('' as Period)}
          onChange={(p) => {
            setPeriod(p);
            setFrom('');
          }}
        />
        <div className={styles.field}>
          <span>Or from</span>
          <DateField label="Or from" value={from} max={localToday()} onChange={setFrom} optional />
        </div>
        <label className={styles.field}>
          Compare with
          <input
            value={typed}
            placeholder={DEFAULT_INDEX}
            onChange={(e) => {
              setTyped(e.target.value);
            }}
            onBlur={commit}
            onKeyDown={(e) => {
              if (e.key === 'Enter') commit();
            }}
          />
        </label>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={taxed}
            onChange={(e) => {
              setTaxed(e.target.checked);
            }}
          />
          Tax its dividends
        </label>
        {account === null && data?.has_funds === true && (
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={funds}
              onChange={(e) => {
                setFunds(e.target.checked);
              }}
            />
            With the funds
          </label>
        )}
      </div>
      <p className={styles.note}>
        Whether what you chose did better than leaving it alone. A look back, not advice: it does
        not say what to buy or sell. The index&apos;s dividends are taxed at Settings ›
        Planner&apos;s rate for the money of your taxed accounts.
      </p>
      <Failed error={query.error} />
      {query.isLoading && <Skeleton label="Reading the decisions…" />}
      <Warnings of={data?.warnings} />
      {data !== undefined && start === undefined && (
        <p className={styles.note}>Nothing to compare yet: add a deposit, a trade or a balance.</p>
      )}
      {data !== undefined && start !== undefined && (
        <>
          <SameMoney data={data} currency={currency} start={start} />
          <section className={styles.section} aria-label="Skill or luck">
            <h2 className={styles.heading}>Skill or luck</h2>
            <table className={planner.table} aria-label="Skill or luck">
              <thead>
                <tr>
                  <th scope="col">Your return less that of</th>
                  <th scope="col" className={styles.num}>
                    Full months
                  </th>
                  <th scope="col" className={styles.num}>
                    A year
                  </th>
                  <th scope="col" className={styles.num}>
                    95% range
                  </th>
                  <th scope="col" className={styles.num}>
                    Tracking error
                  </th>
                  <th scope="col" className={styles.num}>
                    Years to tell
                  </th>
                  <th scope="col">So far</th>
                </tr>
              </thead>
              <tbody>
                {data.evidence_index != null && (
                  <EvidenceRow
                    name={`${data.index ?? 'The index'}, in the period`}
                    evidence={data.evidence_index}
                  />
                )}
                <EvidenceRow
                  name="Left untouched, all the years"
                  evidence={data.evidence_untouched}
                />
              </tbody>
            </table>
            <p className={styles.note}>
              The gap of the time-weighted returns, without the timing of your deposits: its sign
              can differ from the {sign(currency)} above. Tracking error: how much the gap moves in
              a year. Years to tell: until the gap is twice its own error.
            </p>
          </section>
          <PastSales account={account} accounts={accounts} currency={currency} index={index} />
          {data.way != null && (
            <ValueWay way={data.way} currency={currency} start={start} alone={account !== null} />
          )}
          <Contributions data={data} currency={currency} accounts={accounts} />
          <Years data={data} currency={currency} />
        </>
      )}
      {/* Its own reading, of every account: shown once what stands above it is there (QW4). */}
      <div hidden={query.isLoading}>
        <MyRules accounts={accounts} currency={currency} index={index} />
      </div>
    </div>
  );
}
