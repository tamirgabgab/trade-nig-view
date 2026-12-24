import type { Risk } from '../api/accounts.ts';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { symbolName } from '../components/symbolName.ts';
import styles from './Agents.module.css';
import { signedPercent } from './ticketText.ts';

/** A limit's reason, in words. */
const REASONS: Record<string, string> = {
  max_positions: 'positions',
  max_symbol: 'per symbol',
  max_exposure: 'exposure',
  daily_loss: 'daily loss',
};

const counted = (by: Record<string, number>) =>
  Object.entries(by)
    .map(([reason, n]) => `${REASONS[reason] ?? reason} ${String(n)}`)
    .join(', ');

const total = (by: Record<string, number>) => Object.values(by).reduce((a, b) => a + b, 0);

const limit = (v: number | null | undefined, text: (v: number) => string) =>
  v == null ? 'no limit' : text(v);

/**
 * An account's or an agent's limits now (AG4, ADR 0094): its exposure, largest symbol, positions,
 * the day's change and the fall from its peak against each limit, and what the limits cut.
 */
export function RiskCard({ risk, when }: { risk: Risk; when: (t: number) => string }) {
  const l = risk.limits;
  const blocked = total(risk.blocked);
  const trimmed = total(risk.trimmed);
  return (
    <section className={styles.costs} aria-labelledby="risk-title">
      <h3 id="risk-title">Risk</h3>
      <p>
        Exposure {format(risk.exposure_pct, 'percent')} (
        {limit(l.max_exposure_pct, (v) => `limit ${String(v)}%`)}){' · '}
        {risk.largest_symbol !== null
          ? `${symbolName(risk.largest_symbol)} ${format(risk.largest_pct, 'percent')}`
          : 'no symbol held'}{' '}
        ({limit(l.max_symbol_pct, (v) => `limit ${String(v)}% a symbol`)}) · {risk.positions}{' '}
        position(s) ({limit(l.max_positions, (v) => `limit ${String(v)}`)})
      </p>
      <p>
        Today <Gain value={risk.today_pct} text={signedPercent(risk.today_pct)} /> (
        {limit(l.daily_loss_pct, (v) => `stop at −${String(v)}%`)}) · From the peak{' '}
        <Gain value={risk.drawdown_pct} text={signedPercent(risk.drawdown_pct)} /> (
        {limit(l.kill_drawdown_pct, (v) => `kill switch at −${String(v)}%`)})
      </p>
      <p>
        {blocked + trimmed + risk.stops === 0
          ? 'No entry cut by a limit yet.'
          : [
              blocked > 0 && `Blocked ${String(blocked)} (${counted(risk.blocked)})`,
              trimmed > 0 && `Trimmed ${String(trimmed)} (${counted(risk.trimmed)})`,
              risk.stops > 0 && `${String(risk.stops)} daily loss stop(s)`,
            ]
              .filter(Boolean)
              .join(' · ')}
        {risk.killed != null && ` · the kill switch stopped it at ${when(risk.killed)}`}
      </p>
    </section>
  );
}
