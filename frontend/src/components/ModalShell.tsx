import { X } from 'lucide-react';
import { useEffect, useId, useRef, type ReactNode, type RefObject } from 'react';

import { GuideButton } from './GuideButton.tsx';
import styles from './ModalShell.module.css';
import { dialogOpened } from './openDialogs.ts';
import { useBackCloses } from './useBackCloses.ts';
import { restoreFocus, type OverlayAttrs } from './usePresence.ts';

/** Focusable elements, for the Tab trap. */
const FOCUSABLE =
  'button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])';

interface ModalShellProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
  /** Exit animation attributes from usePresence. */
  attrs?: OverlayAttrs | undefined;
  /** Focused on open (the first control when omitted). */
  initialFocus?: RefObject<HTMLElement | null>;
  role?: 'dialog' | 'alertdialog';
  /** Show the × button in the header. */
  closeButton?: boolean;
  className?: string | undefined;
  /** Its section of the user guide (`guide-chart#layouts`): a `?` in the header opens it. */
  guide?: string | undefined;
}

/**
 * A modal dialog: dimmed backdrop (a click on it closes), titled header, Esc and Back close it
 * (UX9), Tab stays inside, focus goes in on open and back to the opener on close.
 */
export function ModalShell({
  title,
  onClose,
  children,
  attrs,
  initialFocus,
  role = 'dialog',
  closeButton = true,
  className,
  guide,
}: ModalShellProps) {
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  useBackCloses(onClose);
  useEffect(dialogOpened, []);

  useEffect(() => {
    const previous = document.activeElement;
    const dialog = dialogRef.current;
    // The first control, past the header's `?` (opening the dialog to read its guide is rare).
    const target =
      initialFocus?.current ??
      [...(dialog?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])].find(
        (e) => !e.hasAttribute('data-guide'),
      );
    target?.focus();
    return () => {
      restoreFocus(previous, dialog);
    };
  }, [initialFocus]);

  return (
    <div
      className={styles.backdrop}
      {...attrs}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          event.preventDefault();
          event.stopPropagation(); // a dialog over a dialog (NT3's editor): only the top closes
          onClose();
        } else if (event.key === 'Tab') {
          const stops = [...(dialogRef.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])];
          const first = stops[0];
          const last = stops.at(-1);
          if (first === undefined || last === undefined) return;
          if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
            event.preventDefault();
            (event.shiftKey ? last : first).focus();
          }
        }
      }}
    >
      <div
        ref={dialogRef}
        className={[styles.dialog, className].filter(Boolean).join(' ')}
        role={role}
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className={styles.header}>
          <h2 id={titleId} className={styles.title}>
            {title}
          </h2>
          {guide !== undefined && <GuideButton section={guide} before={onClose} />}
          {closeButton && (
            <button type="button" className={styles.close} aria-label="Close" onClick={onClose}>
              <X size={18} aria-hidden="true" />
            </button>
          )}
        </div>
        {children}
      </div>
    </div>
  );
}
