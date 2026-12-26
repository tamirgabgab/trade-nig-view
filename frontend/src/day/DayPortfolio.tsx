import type { LedgerDay } from '../api/day.ts';
import type { LedgerAccount, LedgerCurrency } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { direction, format, inColor } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { Explained } from '../explain/Explained.tsx';
import planner from '../planner/Planner.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { causeName, CURRENCIES, gainMoney, money } from '../portfolio/ledgerView.ts';
import table from '../portfolio/Portfolio.module.css';
import { Warnings } from '../portfolio/Warnings.tsx';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import today from '../today/Today.module.css';
import styles from './Day.module.css';

const percent = (value: number | null | undefined) => format(value, 'fraction', { signed: true });

const signed = (fact: LedgerDay['made_of']) => (fact ? { ...fact, signed: true } : undefined);

/** What the day made, in words and in money; its amount and its percent say where they come from. */
function Result({ data }: { data: LedgerDay }) {
  const { currency } = data;
  if (data.since === null) return <p className={styles.note}>No transactions here yet.</p>;
  if (data.value === null) {
    return (
      <p className={styles.note}>Nothing was held yet: it starts on {formatDay(data.since)}.</p>
    );
  }
  return (
    <>
      <p className={styles.made}>
        <span data-dir={direction(data.made)}>
          <Explained of={signed(data.made_of)} value={data.made}>
            {inColor(gainMoney(data.made, currency))}
          </Explained>{' '}
          (
          <Explained of={signed(data.ret_of)} value={data.ret}>
            {inColor(percent(data.ret))}
          </Explained>
          )
        </span>
      </p>
      <p className={styles.note}>
        Worth {money(data.value, currency)} at its end.
        {data.put_in > 0 && ` You put in ${money(data.put_in, currency)}, not counted as a gain.`}
        {data.put_in < 0 &&
          ` You took out ${money(-data.put_in, currency)}, not counted as a loss.`}
      </p>
      {data.balance && (
        <p className={styles.note}>
          A balance was typed in on this day: it can hold the gain of months.
        </p>
      )}
    </>
  );
}

/** What moved the day, the largest first; its lines add up to it. */
function Causes({ data, accounts }: { data: LedgerDay; accounts: readonly LedgerAccount[] }) {
  if (data.causes.length === 0) return <p className={styles.note}>Nothing moved it.</p>;
  return (
    <>
      <div className={styles.scroll} tabIndex={0} role="group" aria-label="What moved it, scrolls">
        <table className={planner.table} aria-label="What moved it">
          <thead>
            <tr>
              <th scope="col">From</th>
              <th scope="col" className={table.num}>
                Its close
              </th>
              <th scope="col" className={table.num}>
                Made
              </th>
              <th scope="col" className={table.num}>
                Of the day
              </th>
            </tr>
          </thead>
          <tbody>
            {data.causes.map((c) => (
              <tr key={`${c.kind}-${c.name}-${String(c.account_id)}`}>
                <th scope="row">{causeName(c, accounts)}</th>
                <td className={table.num}>
                  {c.move !== null && <Gain value={c.move} text={percent(c.move)} />}
                </td>
                <td className={table.num}>
                  <Gain value={c.amount} text={gainMoney(c.amount, data.currency)} />
                </td>
                <td className={table.num}>
                  <Gain value={c.share} text={percent(c.share)} />
                </td>
              </tr>
            ))}
            <tr>
              <th scope="row">The day</th>
              <td />
              <td className={table.num}>
                <Gain value={data.made} text={gainMoney(data.made, data.currency)} />
              </td>
              <td className={table.num}>
                <Gain value={data.ret} text={percent(data.ret)} />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        Its close: a holding&apos;s own move that day, in its currency; empty with no close that
        day.
        {data.currency === 'ILS' &&
          ' The dollar’s move, on everything held in dollars, is a line of its own.'}
      </p>
    </>
  );
}

/** The real portfolio on the day (WV6): what it made and what moved it, of the account and in the
 *  currency the Portfolio shows. */
export function DayPortfolio({
  accounts,
  account,
  data,
  error,
}: {
  accounts: readonly LedgerAccount[];
  account: number | null;
  data: LedgerDay | undefined;
  error: unknown;
}) {
  const currency = usePortfolioScope((s) => s.currency);
  const pickers = (
    <div className={styles.pickers}>
      <select
        aria-label="Account"
        value={account ?? ''}
        onChange={(e) => {
          usePortfolioScope.setState({
            account: e.target.value === '' ? null : Number(e.target.value),
          });
        }}
      >
        <option value="">All accounts</option>
        {accounts.map((a) => (
          <option key={a.id} value={a.id}>
            {a.name}
          </option>
        ))}
      </select>
      <SegmentedControl<LedgerCurrency>
        label="Currency"
        options={CURRENCIES.map((c) => ({ value: c, label: c }))}
        value={currency}
        onChange={(next) => {
          usePortfolioScope.setState({ currency: next });
        }}
      />
    </div>
  );
  return (
    <>
      <Card
        title="Your portfolio"
        className={today.block}
        actions={
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              useUiStore.getState().openPage('portfolio', 'performance');
            }}
          >
            Open performance
          </Button>
        }
      >
        {accounts.length > 0 && pickers}
        <Failed error={error} />
        {data === undefined && error === null && <Skeleton label="Reading the portfolio…" />}
        {data !== undefined && <Result data={data} />}
        <Warnings of={data?.warnings} />
      </Card>
      {data?.value != null && (
        <Card title="What moved it" className={today.block}>
          <Causes data={data} accounts={accounts} />
        </Card>
      )}
    </>
  );
}
