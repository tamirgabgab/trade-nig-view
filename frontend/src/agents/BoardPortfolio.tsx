import { useState } from 'react';

import type { Board } from '../api/agents.ts';
import type { Schemas } from '../api/client.ts';
import { format } from '../components/formatNumber.ts';
import { symbolName } from '../components/symbolName.ts';
import styles from './Agents.module.css';
import { money, unitsNumber } from './ticketText.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';

type Weighting = Schemas['BoardPortfolio']['weighting'];

const WEIGHTINGS: readonly [Weighting, string][] = [
  ['equal', 'Equal'],
  ['risk_parity', 'Risk parity'],
];

/** A limit's cut, in words. */
const CUTS: Record<string, string> = {
  max_positions: 'positions limit',
  max_symbol: 'per-symbol limit',
  max_exposure: 'exposure limit',
};

/**
 * The board's recommended portfolio (AG4, ADR 0094): the capital over the tickets that leave a
 * position, equally (1/N each, N the board's count) or by risk parity, through the profile's limits; each one's
 * dollars and units, the limit that cut it, and the cash left.
 */
export function BoardPortfolio({ board }: { board: Board }) {
  const [weighting, setWeighting] = useState<Weighting>('equal');
  const p = (board.portfolios ?? []).find((x) => x.weighting === weighting);
  if (p === undefined || p.allocations.length === 0) return null;
  return (
    <section className={styles.costs} aria-labelledby="board-portfolio">
      <h3 id="board-portfolio">Capital split</h3>
      <SegmentedControl
        label="Weights"
        options={WEIGHTINGS.map(([value, label]) => ({ value, label }))}
        value={weighting}
        onChange={setWeighting}
      />
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col">Symbol</th>
            <th scope="col">Weight</th>
            <th scope="col">Amount ($)</th>
            <th scope="col">Units</th>
            <th scope="col">Cut by</th>
          </tr>
        </thead>
        <tbody>
          {p.allocations.map((a) => (
            <tr key={a.symbol}>
              <th scope="row">{symbolName(a.symbol)}</th>
              <td>{a.asked_pct != null ? format(a.asked_pct, 'percent') : 'no forecast'}</td>
              <td>{format(a.amount, 'money')}</td>
              <td>{a.units != null ? unitsNumber(a.units) : '—'}</td>
              <td>{a.cut != null ? (CUTS[a.cut] ?? a.cut) : ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        Cash left {money(p.cash)} of {money(board.capital)}
        {weighting === 'risk_parity' &&
          ` · each weight ${format(p.target_volatility_pct, 'percent')} a year over ${format(board.count, 'count')} times its symbol’s volatility forecast`}
      </p>
    </section>
  );
}
