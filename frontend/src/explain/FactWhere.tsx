import type { Fact } from '../api/explain.ts';
import styles from './Explain.module.css';
import { whereText } from './explainView.ts';
import { FactLinkButton } from './FactLinkButton.tsx';

/** A fact's source and day, what is wrong with it (old, typed by hand), and the way to it. */
export function FactWhere({ fact }: { fact: Fact }) {
  const where = whereText(fact);
  if (where === '' && !fact.mark && !fact.link) return null;
  return (
    <p className={styles.where}>
      <span>
        {where}
        {fact.mark && <span className={styles.mark}>{fact.mark}</span>}
      </span>
      {fact.link && <FactLinkButton link={fact.link} />}
    </p>
  );
}
