import { CircleQuestionMark, Info } from 'lucide-react';
import { useEffect, useId, useRef, useState, type ReactNode } from 'react';

import { IconButton } from './IconButton.tsx';
import styles from './InfoPopover.module.css';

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

  useEffect(() => {
    if (!open) return;
    box.current?.focus();
    const close = (refocus: boolean) => {
      setOpen(false);
      if (refocus) button.current?.focus();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return;
      e.preventDefault(); // not the floating sidebar's Esc too (this listener captures: it runs first)
      close(true);
    };
    const onDown = (e: PointerEvent) => {
      const t = e.target;
      if (t instanceof Node && (box.current?.contains(t) || button.current?.contains(t))) return;
      close(false);
    };
    window.addEventListener('keydown', onKey, true);
    window.addEventListener('pointerdown', onDown);
    return () => {
      window.removeEventListener('keydown', onKey, true);
      window.removeEventListener('pointerdown', onDown);
    };
  }, [open]);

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
