import { CircleQuestionMark, Info } from 'lucide-react';
import { useId, useRef, useState, type ReactNode } from 'react';

import { IconButton } from './IconButton.tsx';
import styles from './InfoPopover.module.css';
import { usePopoverDismiss } from './usePopoverDismiss.ts';

/**
 * An "i" (facts) or "?" (how it works) beside a heading (UX8): the text a panel would otherwise
 * repeat, in a small non-modal dialog. It takes the focus when it opens; Esc or a click outside
 * closes it and the focus goes back to its button. It opens leftwards: it sits at a panel's
 * right edge.
 */
export function InfoPopover({
  kind,
  label,
  children,
}: {
  kind: 'info' | 'help';
  /** The button's and the dialog's name: "About the Position profile". */
  label: string;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const id = useId();

  usePopoverDismiss(open, box, button, setOpen);

  return (
    <span className={styles.anchor}>
      <IconButton
        ref={button}
        label={label}
        icon={kind === 'info' ? <Info size={16} /> : <CircleQuestionMark size={16} />}
        tooltipSide="bottom-end"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      />
      {open && (
        <div
          ref={box}
          id={id}
          role="dialog"
          aria-label={label}
          tabIndex={-1}
          className={styles.box}
        >
          {children}
        </div>
      )}
    </span>
  );
}
