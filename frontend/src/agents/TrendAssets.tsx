import type { TrendNow } from '../api/accounts.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { SymbolButton } from '../components/SymbolButton.tsx';
import { symbolName } from '../components/symbolName.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { price, unitsNumber } from './ticketText.ts';

/** What a trend portfolio's account holds and, after a rebalance's close, what the next open buys
 *  and sells (BT4). */
export function TrendAssets({ now }: { now: TrendNow }) {
  const trades = now.legs.some((leg) => leg.move !== 0);
  const ended = now.legs.filter((leg) => leg.ended !== null);
  return (
    <>
      <p className={research.note}>
        {trades
          ? `Decided at the close of ${formatDay(now.decided)}: the next open buys and sells what is below, about.`
          : `Nothing to buy or sell since its rebalance of ${formatDay(now.decided)}.`}{' '}
        Its next rebalance is decided at the close of {formatDay(now.next)}.
      </p>
      {ended.map((leg) => (
        <p key={leg.symbol} className={research.note}>
          {symbolName(leg.symbol)} stopped trading: its last bar is of {formatDay(leg.ended ?? '')}.{' '}
          {leg.units > 0
            ? 'It stays at its last price and is sold at it at the next rebalance.'
            : 'It is out of the account for good.'}
        </p>
      ))}
      <table className={styles.table} aria-label="Assets of the account">
        <thead>
          <tr>
            <th scope="col">Symbol</th>
            <th scope="col">Next open</th>
            <th scope="col" title="Of the account, at the last close">
              Share now
            </th>
            <th scope="col" title="Of the account, as the rebalance decided">
              Share decided
            </th>
            <th scope="col">Units</th>
            <th scope="col">Last close</th>
          </tr>
        </thead>
        <tbody>
          {now.legs.map((leg) => (
            <tr key={leg.symbol}>
              <th scope="row">
                <SymbolButton symbol={leg.symbol} />
              </th>
              <td>
                {leg.move === 0
                  ? '—'
                  : `${leg.move > 0 ? 'Buy' : 'Sell'} ${unitsNumber(Math.abs(leg.move))}`}
              </td>
              <td>{format(leg.share, 'percent')}</td>
              <td>{format(leg.target, 'percent')}</td>
              <td>{unitsNumber(leg.units)}</td>
              <td>{price(leg.price)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
