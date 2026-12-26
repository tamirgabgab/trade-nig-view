import type { Address, Fact } from '../api/explain.ts';
import styles from './Explain.module.css';
import { factText } from './explainView.ts';
import { FactWhere } from './FactWhere.tsx';

/** One part of an explained number: its value and where it is from; one with parts of its own
 *  opens them. */
export function FactRow({
  fact,
  operator,
  onOpen,
}: {
  fact: Fact;
  operator: string | undefined;
  onOpen: (next: Address | Fact) => void;
}) {
  const next = fact.ask ?? ((fact.parts?.length ?? 0) > 0 ? fact : null);
  const line = (
    <>
      <span className={styles.operator}>{operator}</span>
      <span className={styles.label}>{fact.label}</span>
      <span className={styles.value}>{factText(fact)}</span>
    </>
  );
  return (
    <li>
      {next === null ? (
        <div className={styles.row}>{line}</div>
      ) : (
        <button
          type="button"
          className={styles.row}
          onClick={() => {
            onOpen(next);
          }}
        >
          {line}
        </button>
      )}
      <FactWhere fact={fact} />
    </li>
  );
}
