import { useState } from 'react';

import type { Board } from '../api/agents.ts';
import type { Schemas } from '../api/client.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { money, unitsText } from './ticketText.ts';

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
  daily_loss: 'daily loss stop',
};

/**
 * The board's recommended portfolio (AG4, ADR 0093): the capital over the tickets that leave a
 * position, equally (a fifth each) or by risk parity, through the profile's limits; each one's
 * dollars and units, the limit that cut it, and the cash left.
 */
export function BoardPortfolio({ board }: { board: Board }) {
  const [weighting, setWeighting] = useState<Weighting>('equal');
  const p = (board.portfolios ?? []).find((x) => x.weighting === weighting);
  if (p === undefined || p.allocations.length === 0) return null;
  return (
    <section className={styles.costs} aria-labelledby="board-portfolio">
      <h3 id="board-portfolio">Portfolio</h3>
      <div className={research.group} role="group" aria-label="Weights">
        {WEIGHTINGS.map(([id, name]) => (
          <button
            key={id}
            type="button"
            className={research.choice}
            aria-pressed={weighting === id}
            onClick={() => {
              setWeighting(id);
            }}
          >
            {name}
          </button>
        ))}
      </div>
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col">Symbol</th>
            <th scope="col">Weight</th>
            <th scope="col">Amount</th>
            <th scope="col">Units</th>
            <th scope="col">Cut by</th>
          </tr>
        </thead>
        <tbody>
          {p.allocations.map((a) => (
            <tr key={a.symbol}>
              <th scope="row">{a.symbol}</th>
              <td>{a.asked_pct != null ? `${a.asked_pct.toFixed(1)}%` : 'no forecast'}</td>
              <td>{money(a.amount)}</td>
              <td>{a.units != null ? unitsText(a.units) : '—'}</td>
              <td>{a.cut != null ? (CUTS[a.cut] ?? a.cut) : ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        Cash left {money(p.cash)} of {money(board.capital)}
        {weighting === 'risk_parity' &&
          ` · each weight ${String(p.target_volatility_pct)}% a year over five times its symbol’s volatility forecast`}
      </p>
    </section>
  );
}
