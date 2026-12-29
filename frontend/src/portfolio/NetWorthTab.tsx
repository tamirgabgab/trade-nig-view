import { useState } from 'react';
import { createPortal } from 'react-dom';

import type { Fact } from '../api/explain.ts';
import { useLedgerIfSold, type LedgerNetWorth } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { Explained } from '../explain/Explained.tsx';
import planner from '../planner/Planner.module.css';
import { ApartmentSelect } from './ApartmentSelect.tsx';
import { gainMoney, money } from './ledgerView.ts';
import { Loans } from './Loans.tsx';
import { MortgageDialog } from './MortgageDialog.tsx';
import { NotComputed } from './NotComputed.tsx';
import { OtherAssets } from './OtherAssets.tsx';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { TakenOff } from './TakenOff.tsx';
import { useEmployer } from './useEmployer.ts';
import { HOME_TAB, NO_APARTMENT, useNetWorth } from './useNetWorth.ts';
import { useTaxKey } from './useTaxKey.ts';
import { WorthChart } from './WorthChart.tsx';
import { ASSET_KINDS, GROUPS, totalOn, valueOn, yearStart } from './worthView.ts';

const ils = (v: number | null | undefined) => money(v, 'ILS');

/** What stays if all were sold today: the portfolio's, the apartment's, the employer's shares'
 *  (WV8), and what is typed here (DH4). */
function soldFact(
  portfolio: number,
  apartment: number | undefined,
  shares: number | undefined,
  assets: number | undefined,
  loans: number | undefined,
) {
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
    ...part('The other assets, at their whole value', assets, { source: 'Typed by you' }),
    ...part('The loans', loans, { source: 'Their terms and the bank’s balances you typed' }),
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

/** What each part was at the year's start and is now (DH4). */
function SinceYearStart({ worth }: { worth: LedgerNetWorth }) {
  const start = yearStart(worth.days);
  const rows = [
    ...worth.parts.map((p) => ({
      name: GROUPS[p.group].name,
      then: valueOn(worth, p.group, start),
      now: valueOn(worth, p.group, -1),
    })),
    { name: 'Net worth', then: totalOn(worth, start), now: totalOn(worth, -1) },
  ];
  return (
    <table className={`${planner.table} ${styles.pairs}`} aria-label="Net worth by its parts">
      <thead>
        <tr>
          <th scope="col">Part</th>
          <th scope="col" className={styles.num}>
            {formatDay(worth.days[start] ?? '')}
          </th>
          <th scope="col" className={styles.num}>
            {formatDay(worth.days.at(-1) ?? '')}
          </th>
          <th scope="col" className={styles.num}>
            Change
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map(({ name, then, now }, i) => (
          <tr key={name} className={i === rows.length - 1 ? styles.total : undefined}>
            <th scope="row">{name}</th>
            <td className={styles.num}>{ils(then)}</td>
            <td className={styles.num}>{ils(now)}</td>
            <td className={styles.num}>{gainMoney(now - then, 'ILS')}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * Net worth (XY16, answer 8; DH4): every real account's value in shekels; with an apartment picked,
 * its value less the mortgage's balance as the Planner simulates it (a Planner scenario's, or the
 * Apartment tab's as it stands), or the bank's typed here; the assets and the loans typed here; the
 * employer's vested shares (RM10); what stays if all were sold today (RM1), and what it was made of
 * by day.
 */
export function NetWorthTab() {
  const { choice, setChoice, scenarios, worth, bare, error: unread } = useNetWorth();
  const [mortgage, setMortgage] = useState(false);
  const home = worth?.apartment ?? undefined;
  const sold = useLedgerIfSold(useTaxKey());
  const employer = useEmployer();
  const shares = employer.data?.awards.length ? employer.data : undefined;
  const owned = worth?.assets.length
    ? worth.assets.reduce((s, a) => s + (a.now ?? 0), 0)
    : undefined;
  const owed = worth?.loans.length ? valueOn(worth, 'loans', -1) : undefined;
  const after =
    sold.data && soldFact(sold.data.after_tax, home?.after_sale, shares?.after_tax, owned, owed);
  // The table and the chart come at once, with the rows of the tax and the shares (QW4).
  const read = worth !== undefined && sold.isFetched && employer.isFetched;
  const error = unread ?? sold.error ?? employer.error;
  const empty = worth?.parts.length === 0 && shares === undefined;
  return (
    <div aria-label="Net worth">
      <div className={styles.bar}>
        <ApartmentSelect choice={choice} onChange={setChoice} scenarios={scenarios} />
        {home !== undefined && home.loan > 0 && (
          <Button
            onClick={() => {
              setMortgage(true);
            }}
          >
            Mortgage balance from the bank…
          </Button>
        )}
      </div>
      <p className={styles.note}>
        Every real account in shekels (a Model portfolio is never in it), and the assets and loans
        typed below.{' '}
        {choice === NO_APARTMENT
          ? 'Pick a Planner scenario (or save one) to add its apartment, less the mortgage’s balance.'
          : 'The apartment’s value and the mortgage’s balance are the Planner’s simulation of it: none before its purchase, held at its last month after its end.'}
        {worth?.mortgage.length ? ' The balance goes on from the bank’s, typed by you.' : ''}
      </p>
      <Failed error={error} />
      {bare && <p className={styles.warning}>This scenario has no apartment.</p>}
      <Warnings of={worth?.warnings} />
      {home !== undefined && worth?.assets.some((a) => a.kind === 'real_estate') && (
        <p className={styles.note}>
          Both the Planner’s apartment and the real estate typed below are counted: check that they
          are not the same one.
        </p>
      )}
      {!read && error === null && <Skeleton label="Reading the net worth…" />}
      {read && empty && (
        <p className={styles.note}>No value yet: add a deposit, a trade, a balance or an asset.</p>
      )}
      {read && !empty && (
        <>
          <table className={`${planner.table} ${styles.pairs}`} aria-label="Net worth today">
            <tbody>
              <tr>
                <th scope="row">Portfolio</th>
                <td className={styles.num}>
                  <Explained of={{ number: 'value' }} value={valueOn(worth, 'portfolio', -1)}>
                    {ils(valueOn(worth, 'portfolio', -1))}
                  </Explained>
                </td>
              </tr>
              {home !== undefined && (
                <>
                  <tr>
                    <th scope="row">Apartment</th>
                    <td className={styles.num}>{ils(home.value)}</td>
                  </tr>
                  <tr>
                    <th scope="row">Mortgage balance</th>
                    <td className={styles.num}>{ils(-home.balance)}</td>
                  </tr>
                </>
              )}
              {ASSET_KINDS.filter((kind) => worth.assets.some((a) => a.kind === kind)).map(
                (kind) => (
                  <tr key={kind}>
                    <th scope="row">{GROUPS[kind].name}</th>
                    <td className={styles.num}>{ils(valueOn(worth, kind, -1))}</td>
                  </tr>
                ),
              )}
              {owed !== undefined && (
                <tr>
                  <th scope="row">Loans</th>
                  <td className={styles.num}>{ils(owed)}</td>
                </tr>
              )}
              {shares !== undefined && (
                <tr>
                  <th scope="row">Employer’s shares, vested</th>
                  <td className={styles.num}>{ils(shares.value)}</td>
                </tr>
              )}
              <tr>
                <th scope="row">Net worth</th>
                <td className={styles.num}>{ils(totalOn(worth, -1) + (shares?.value ?? 0))}</td>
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
                  {home !== undefined && (
                    <tr>
                      <th scope="row">Apartment’s tax and selling costs</th>
                      <td className={styles.num}>
                        {ils(home.after_sale - (home.value - home.balance))}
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
                {home !== undefined &&
                  'The apartment’s are the Planner’s: its betterment tax, selling costs and early repayment.'}{' '}
                {owned !== undefined &&
                  'The other assets are at their whole value: no tax or cost of selling them is counted.'}{' '}
                An estimate, not tax advice.
              </p>
              <NotComputed items={sold.data.not_modelled} />
              <Warnings of={sold.data.warnings} />
            </>
          )}
          <Warnings of={shares?.warnings.filter((w) => sold.data?.warnings.includes(w) !== true)} />
          {worth.parts.length > 0 && (
            <section className={styles.section} aria-label="Net worth chart">
              <h2 className={styles.heading}>What it is made of</h2>
              {shares !== undefined && (
                <p className={styles.note}>
                  Without the employer’s shares: the days you sold some are not recorded.
                </p>
              )}
              <WorthChart worth={worth} />
              <SinceYearStart worth={worth} />
            </section>
          )}
        </>
      )}
      {worth !== undefined && (
        <>
          <OtherAssets assets={worth.assets} />
          <Loans loans={worth.loans} />
        </>
      )}
      {mortgage &&
        home !== undefined &&
        createPortal(
          <MortgageDialog
            apartment={choice}
            name={choice === HOME_TAB ? 'the Planner’s Apartment tab' : choice}
            mortgage={home}
            balances={worth?.mortgage ?? []}
            onClose={() => {
              setMortgage(false);
            }}
          />,
          document.body,
        )}
    </div>
  );
}
