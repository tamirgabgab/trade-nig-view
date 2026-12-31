import { useUiStore } from '../../store/uiStore.ts';
import styles from '../Planner.module.css';

/** Beside a typed early-repayment percentage (MG5): where the fee of the law is computed. */
export function LawFee({ typed }: { typed: string }) {
  return (
    <p className={styles.note}>
      {typed} The most the law allows, track by track, is in the{' '}
      <button
        type="button"
        className={styles.link}
        onClick={() => {
          useUiStore.getState().openPage('planner', 'mortgage');
        }}
      >
        Mortgage tab
      </button>
      .
    </p>
  );
}
