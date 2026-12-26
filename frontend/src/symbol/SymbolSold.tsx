import { useLedgerDecisions } from '../api/ledger.ts';
import { Gain } from '../components/Gain.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import day from '../day/Day.module.css';
import planner from '../planner/Planner.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { DEFAULT_INDEX, gainMoney, money } from '../portfolio/ledgerView.ts';
import portfolio from '../portfolio/Portfolio.module.css';
import { useTaxKey } from '../portfolio/useTaxKey.ts';

/** What a symbol sold in full made: its line of the Decisions tab's "What made the profit", asked
 *  as that tab first asks it (since the start, in shekels, every real account). */
export function SymbolSold({
  names,
  ahead,
}: {
  names: readonly string[];
  /** A transaction in it is dated after today: the holdings count it already, what it made does not. */
  ahead: boolean;
}) {
  const { data, error } = useLedgerDecisions(
    {
      account_id: undefined,
      currency: 'ILS',
      index: DEFAULT_INDEX,
      dividend_tax: true,
      funds: true,
      period: 'all',
      start: undefined,
    },
    useTaxKey(),
  );
  const made = data?.contributions.filter((c) => c.kind === 'holding' && names.includes(c.name));
  return (
    <>
      <p className={day.note}>
        {ahead
          ? 'Not held once the transactions you dated ahead are counted. What it made until today:'
          : 'Not held now: sold in full. What it made while you held it:'}
      </p>
      <Failed error={error} what="What it made could not be read" />
      {made === undefined ? (
        error === null && <Skeleton label="Reading what it made…" />
      ) : made.length === 0 ? (
        <p className={day.note}>Not known: the portfolio has no value of its days.</p>
      ) : (
        <div className={day.scroll}>
          <table className={planner.table} aria-label="What it made">
            <thead>
              <tr>
                <td />
                {['Price', 'Dollar', 'Dividends after tax', 'Costs', 'Total'].map((name) => (
                  <th key={name} scope="col" className={portfolio.num}>
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {made.map((c) => (
                <tr key={c.name}>
                  <th scope="row">{c.name}</th>
                  <td className={portfolio.num}>
                    <Gain value={c.price} text={gainMoney(c.price, 'ILS')} />
                  </td>
                  <td className={portfolio.num}>
                    <Gain value={c.dollar} text={gainMoney(c.dollar, 'ILS')} />
                  </td>
                  <td className={portfolio.num}>{money(c.dividends, 'ILS')}</td>
                  <td className={portfolio.num}>{money(c.fees, 'ILS')}</td>
                  <td className={portfolio.num}>
                    <Gain value={c.total} text={gainMoney(c.total, 'ILS')} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
