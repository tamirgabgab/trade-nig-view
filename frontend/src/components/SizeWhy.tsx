import styles from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { unitsNumber } from '../agents/ticketText.ts';
import { LIMITS } from './sizingView.ts';
import { RULES, type SizeExplain, shownValue, STATES } from './whyView.ts';

/**
 * The Check tab's "why" card (DT12, ADR 0132): each limit's arithmetic, the stop at which
 * another kind of limit would bind, the stop at which reward to risk falls to the minimum, and
 * every rule of the check with its value against its threshold. Read only.
 */
export function SizeWhy({ e, decimals }: { e: SizeExplain; decimals: number }) {
  const price = (x: number | null) => format(x, 'price', { decimals });
  const money = (x: number | null) => format(x, 'money', { currency: '$' });
  const f = e.stop_flip;
  const kind = (k: 'risk' | 'price' | null) => (k === 'risk' ? 'a loss at the stop' : 'a value');
  return (
    <>
      <section className={styles.section} aria-label="How it is sized">
        <h3 className={styles.heading}>How each limit is computed</h3>
        <div
          className={styles.scroll}
          tabIndex={0}
          role="group"
          aria-label="Limit arithmetic, scrolls sideways"
        >
          <table className={styles.table} aria-label="Limit arithmetic">
            <thead>
              <tr>
                <th scope="col">Limit</th>
                <th scope="col">Made of</th>
                <th scope="col">Allows</th>
                <th scope="col">Divided by</th>
                <th scope="col">Units, then whole</th>
              </tr>
            </thead>
            <tbody>
              {e.limits.map((m) => (
                <tr key={m.id} aria-current={m.id === e.binding ? 'true' : undefined}>
                  <th scope="row">
                    {LIMITS[m.id]}
                    {m.id === e.binding && ' (binding)'}
                  </th>
                  <td>
                    {m.inputs
                      .map((i) => `${i.name} ${shownValue(i.value, i.kind, decimals)}`)
                      .join(', ')}
                  </td>
                  <td>{m.money === null ? 'Off' : money(m.money)}</td>
                  <td>
                    {m.per === 'risk'
                      ? `the risk a unit, ${price(e.risk)}`
                      : `the price, ${price(e.price)}`}
                  </td>
                  <td>
                    {m.units_raw === null
                      ? '—'
                      : `${format(m.units_raw, 'number', { yours: true })} → ${m.units === null ? '—' : unitsNumber(m.units)}`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className={styles.note}>
          {f.stop === null
            ? `The stop that would change the binding kind of limit: none${f.why === null ? '' : `, ${f.why}`}.`
            : `Sized as this screen would after the stop moves (no History Run, so no Kelly and a thin ladder), a limit on ${kind(f.now)} binds now; with the stop at ${price(f.stop)} (a risk of ${price(f.risk)} a unit) the other kind would.`}{' '}
          {e.stop_reward_risk === null
            ? 'No stop gives the minimum reward to risk: the target is not past the entry.'
            : `Reward to risk falls to your minimum with the stop at ${price(e.stop_reward_risk)}: farther, the check blocks.`}
        </p>
      </section>
      <section className={styles.section} aria-label="Every rule">
        <h3 className={styles.heading}>Every rule of the check</h3>
        <div
          className={styles.scroll}
          tabIndex={0}
          role="group"
          aria-label="Check rules, scrolls sideways"
        >
          <table className={styles.table} aria-label="Check rules">
            <thead>
              <tr>
                <th scope="col">Rule</th>
                <th scope="col">State</th>
                <th scope="col">Value</th>
                <th scope="col">Threshold</th>
                <th scope="col">Room</th>
              </tr>
            </thead>
            <tbody>
              {e.rules.map((r) => (
                <tr key={r.code}>
                  <th scope="row">{RULES[r.code]}</th>
                  <td>
                    {STATES[r.state]}
                    {r.note !== null && `: ${r.note}`}
                  </td>
                  <td>{shownValue(r.value, r.kind, decimals)}</td>
                  <td>
                    {r.threshold === null
                      ? '—'
                      : `${r.op} ${shownValue(r.threshold, r.kind, decimals)}`}
                  </td>
                  <td>{shownValue(r.margin, r.kind, decimals)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
