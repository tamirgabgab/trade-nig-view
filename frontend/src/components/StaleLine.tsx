import type { RefObject } from 'react';

import { Button } from './Button.tsx';
import styles from './StaleLine.module.css';

/** The line over results that are no longer the inputs' own (UI1, ADR 0254), and its button. The
 *  results under it take the module's `results` class and `data-stale`. */
export function StaleLine({
  text,
  action = 'Run again',
  running = false,
  disabled = false,
  results,
  onAgain,
  className = '',
}: {
  text: string;
  action?: string;
  running?: boolean;
  disabled?: boolean;
  /** The results: the button goes once they are new, so the keyboard goes on from them. */
  results: RefObject<HTMLElement | null>;
  onAgain: () => void;
  className?: string | undefined;
}) {
  return (
    <div className={`${styles.line} ${className}`}>
      <span>{text}</span>
      <Button
        size="sm"
        disabled={running || disabled}
        onClick={() => {
          results.current?.focus({ preventScroll: true });
          onAgain();
        }}
      >
        {running ? 'Running…' : action}
      </Button>
    </div>
  );
}
