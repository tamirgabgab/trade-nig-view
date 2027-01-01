import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { flushSync } from 'react-dom';

import { ModalShell } from '../components/ModalShell.tsx';
import styles from './Phone.module.css';

export type Choice = readonly [name: string, go: () => void, Icon?: LucideIcon];

/** A list of places, each a row for a finger; Back closes it. */
export function Choices({
  title,
  choices,
  onClose,
  children,
}: {
  title: string;
  choices: readonly Choice[];
  onClose: () => void;
  children?: ReactNode;
}) {
  return (
    <ModalShell title={title} onClose={onClose} className={styles.sheet}>
      <ul className={styles.choices}>
        {choices.map(([name, go, Icon]) => (
          <li key={name}>
            <button
              type="button"
              className={styles.choice}
              onClick={() => {
                flushSync(onClose); // its history entry goes first, so Back skips the list
                go();
              }}
            >
              {Icon !== undefined && <Icon size={22} aria-hidden="true" />}
              {name}
            </button>
          </li>
        ))}
      </ul>
      {children}
    </ModalShell>
  );
}
