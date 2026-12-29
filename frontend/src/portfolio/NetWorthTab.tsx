import type { Fact } from '../api/explain.ts';
import { useLedgerIfSold, useLedgerPerformance } from '../api/ledger.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import { localToday } from '../components/lessonsView.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { Explained } from '../explain/Explained.tsx';
import planner from '../planner/Planner.module.css';
import { ApartmentSelect } from './ApartmentSelect.tsx';
import { money, netWorth } from './ledgerView.ts';
import { NotComputed } from './NotComputed.tsx';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { TakenOff } from './TakenOff.tsx';
import { NO_APARTMENT, useApartment } from './useApartment.ts';
import { useEmployer } from './useEmployer.ts';
import { useTaxKey } from './useTaxKey.ts';

const ils = (v: number | null | undefined) => money(v, 'ILS');

/** What stays if all were sold today: the portfolio's, the apartment's and the employer's shares'
 *  (WV8). */
function soldFact(portfolio: number, apartment: number | undefined, shares: number | undefined) {
  const part = (label: string, value: number | undefined, rest: Partial<Fact>): Fact[] =>
    value === undefined ? [] : [{ label, value, kind: 'money', currency: 'ILS', ...rest }];
  const parts = [
    ...part('The portfolio', portfolio, { ask: { number: 'after_tax' } }),
    ...part('The apartment, less its mortgage, tax and selling costs', apartment, {
      source: 'The Planner’s simulation of it',
    }),
    ...part('The employer’s vested shares, less their tax', shares, {
      source: 'Planner › Equity',
    }),
  ];
  const value = parts.reduce((s, p) => s + p.value, 0);
  const label = 'If all were sold today';
  return { label, value, kind: 'money', currency: 'ILS', how: 'sum', parts } satisfies Fact;
}

/** The tax row when the losses would save tax (`tax` below 0): 0, as the row has it (WV8). */
const noTax = (tax: number): Fact => ({
  label: 'Portfolio’s tax if sold today',
  value: 0,
  kind: 'money',
  currency: 'ILS',
  how: 'rule',
  rule: 'What the losses would save is not counted here',
  parts: [
    {
      label: 'Tax if all were sold today',
      value: tax,
      kind: 'money',
      currency: 'ILS',
      ask: { number: 'tax' },
    },
  ],
});

/**
 * Net worth (XY16, answer 8): every real account's value in shekels, and with an apartment
 * picked, its value less the mortgage's balance as the Planner simulates it (a Planner
 * scenario's, or the Apartment tab's as it stands); the employer's vested shares (RM10); and what
 * stays if all were sold today (RM1).
 */
export function NetWorthTab() {
  const zone = useDisplayTimeZone();
  const portfolio = useLedgerPerformance(null, 'ILS', '');
  const { choice, setChoice, scenarios, home, path } = useApartment();
  const days = portfolio.data?.days ?? [];
  const value = portfolio.data?.value ?? [];
  const total = netWorth(days, value, path);
  const last = path.filter((p) => p.date <= (days.at(-1) ?? localToday())).at(-1);
  const now = total.at(-1) ?? (last === undefined ? 0 : last.value - last.balance);
  const sold = useLedgerIfSold(useTaxKey());
  const employer = useEmployer();
  const shares = employer.data?.awards.length ? employer.data : undefined;
  const after = sold.data && soldFact(sold.data.after_tax, last?.net_worth, shares?.after_tax);
  const valued = days.length > 0;
  // The table and the chart come at once, with the rows of the tax and the shares (QW4).
  const read = portfolio.isFetched && sold.isFetched && employer.isFetched;
  const error = portfolio.error ?? home.error ?? sold.error ?? employer.error;
  return (
    <div aria-label="Net worth">
      <div className={styles.bar}>
        <ApartmentSelect choice={choice} onChange={setChoice} scenarios={scenarios} />
      </div>
      <p className={styles.note}>
        Every real account in shekels (a Model portfolio is never in it).{' '}
        {choice === NO_APARTMENT
          ? 'Pick a Planner scenario (or save one) to add its apartment, less the mortgage’s balance.'
          : 'The apartment’s value and the mortgage’s balance are the Planner’s simulation of it: none before its purchase, held at its last month after its end.'}
      </p>
      <Failed error={error} />
      {home.data === null && <p className={styles.warning}>This scenario has no apartment.</p>}
      {!read && <Skeleton label="Reading the net worth…" />}
      {read && portfolio.data !== undefined && !valued && shares === undefined && (
        <p className={styles.note}>No value yet: add a deposit, a trade or a balance.</p>
      )}
      {read && portfolio.data !== undefined && (valued || shares !== undefined) && (
        <>
          <table className={`${planner.table} ${styles.pairs}`} aria-label="Net worth today">
            <tbody>
              <tr>
                <th scope="row">Portfolio</th>
                <td className={styles.num}>
                  <Explained of={{ number: 'value' }} value={value.at(-1)}>
                    {ils(value.at(-1) ?? 0)}
                  </Explained>
                </td>
              </tr>
              {last !== undefined && (
                <>
                  <tr>
                    <th scope="row">Apartment</th>
                    <td className={styles.num}>{ils(last.value)}</td>
                  </tr>
                  <tr>
                    <th scope="row">Mortgage balance</th>
                    <td className={styles.num}>{ils(-last.balance)}</td>
                  </tr>
                </>
              )}
              {shares !== undefined && (
                <tr>
                  <th scope="row">Employer’s shares, vested</th>
                  <td className={styles.num}>{ils(shares.value)}</td>
                </tr>
              )}
              <tr>
                <th scope="row">Net worth</th>
                <td className={styles.num}>{ils(now + (shares?.value ?? 0))}</td>
              </tr>
              {sold.data !== undefined && (
                <>
                  <tr>
                    <th scope="row">Portfolio’s tax if sold today</th>
                    <td className={styles.num}>
                      {sold.data.tax >= 0 ? (
                        <TakenOff number="tax" value={sold.data.tax} />
                      ) : (
                        <Explained of={noTax(sold.data.tax)} value={0}>
                          {ils(0)}
                        </Explained>
                      )}
                    </td>
                  </tr>
                  <tr>
                    <th scope="row">Portfolio’s fees if sold today</th>
                    <td className={styles.num}>
                      <TakenOff number="fees" value={sold.data.fees} />
                    </td>
                  </tr>
                  {last !== undefined && (
                    <tr>
                      <th scope="row">Apartment’s tax and selling costs</th>
                      <td className={styles.num}>
                        {ils(last.net_worth - (last.value - last.balance))}
                      </td>
                    </tr>
                  )}
                  {shares !== undefined && (
                    <tr>
                      <th scope="row">Employer’s shares’ tax if sold today</th>
                      <td className={styles.num}>{ils(-shares.tax)}</td>
                    </tr>
                  )}
                  <tr>
                    <th scope="row">If all were sold today</th>
                    <td className={styles.num}>
                      <Explained of={after} value={after?.value}>
                        {ils(after?.value)}
                      </Explained>
                    </td>
                  </tr>
                </>
              )}
              {shares !== undefined && shares.unvested_value > 0 && (
                <tr>
                  <th scope="row">Employer’s shares not vested yet, not counted</th>
                  <td className={styles.num}>{ils(shares.unvested_value)}</td>
                </tr>
              )}
            </tbody>
          </table>
          {sold.data !== undefined && (
            <>
              <p className={styles.note}>
                The tax is what selling everything today would add to this year’s, with your sales
                so far and the carried loss in it.
                {sold.data.tax < 0 &&
                  ` The losses would save ${ils(-sold.data.tax)} of this year’s tax: not counted here.`}
                {sold.data.whole.length > 0 &&
                  ` At their whole value: ${sold.data.whole.join(', ')}.`}{' '}
                {last !== undefined &&
                  'The apartment’s are the Planner’s: its betterment tax, selling costs and early repayment.'}{' '}
                An estimate, not tax advice.
              </p>
              <NotComputed items={sold.data.not_modelled} />
              <Warnings of={sold.data.warnings} />
            </>
          )}
          <Warnings of={shares?.warnings.filter((w) => sold.data?.warnings.includes(w) !== true)} />
          {valued && (
            <section className={styles.section} aria-label="Net worth chart">
              {shares !== undefined && (
                <p className={styles.note}>
                  The chart is without the employer’s shares: the days you sold some are not
                  recorded.
                </p>
              )}
              <EquityChart
                time={days}
                equity={total}
                held={value}
                split={null}
                capital={value[0] ?? 1}
                height={280}
                zone={zone}
                label="Net worth (ILS)"
                heldLabel="Portfolio"
                subject="portfolio"
                drawdown={false}
              />
            </section>
          )}
        </>
      )}
    </div>
  );
}
