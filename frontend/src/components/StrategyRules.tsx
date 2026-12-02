import type { RulesStrategy } from '../api/strategies.ts';
import f from './ForecastPanel.module.css';
import styles from './StrategyPanel.module.css';
import { entryText, exitPlanText, exitsText, groupsText, sizingText } from './strategyText.ts';

/** When a calendar rule fills, if not at the next open. */
const fillText = (fill: string | undefined) =>
  fill === 'open' || fill === 'close' ? `, at this bar's ${fill}` : '';

/** A rules strategy in words (P4 B0); `StrategyEditor` edits it (C0). */
export function StrategyRules({ strategy }: { strategy: RulesStrategy }) {
  const ind = strategy.indicators ?? [];
  const side = (label: string, rules: RulesStrategy['long']) => {
    const entry = groupsText(rules?.entry ?? [], ind);
    const exit = groupsText(rules?.exit ?? [], ind);
    return (
      <>
        <p className={styles.side}>{label}</p>
        {entry.length === 0 ? (
          <p className={f.note}>No entries.</p>
        ) : (
          <ul className={styles.rules} aria-label={`${label} rules`}>
            {entry.map((text, i) => (
              <li key={`e${String(i)}`}>
                {`${i > 0 ? 'or ' : ''}enter when ${text}${fillText(rules?.entry_fill)}`}
              </li>
            ))}
            {exit.map((text, i) => (
              <li key={`x${String(i)}`}>
                {`${i > 0 ? 'or ' : ''}exit when ${text}${fillText(rules?.exit_fill)}`}
              </li>
            ))}
          </ul>
        )}
      </>
    );
  };
  const filters = groupsText(strategy.filters ?? [], ind);
  const exits = exitsText(strategy.exits);
  const plan = exitPlanText(strategy.exits);
  const entry = entryText(strategy.entry ?? undefined, strategy.exits?.atr_length);
  return (
    <>
      {side('Long', strategy.long)}
      {side('Short', strategy.short)}
      {filters.length > 0 && <p className={f.note}>Entries only while {filters.join(', or ')}.</p>}
      {entry !== null && <p className={f.note}>Enters with {entry}.</p>}
      {exits.length > 0 && <p className={f.note}>Also exits {exits.join(', ')}.</p>}
      {plan.length > 0 && <p className={f.note}>Then {plan.join(', and ')}.</p>}
      {sizingText(strategy.sizing) !== 'all of the equity' && (
        <p className={f.note}>Trades {sizingText(strategy.sizing)}.</p>
      )}
    </>
  );
}
