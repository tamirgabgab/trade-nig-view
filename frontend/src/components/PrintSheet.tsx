import { useEffect, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

import styles from './PrintReport.module.css';

/** The body's class while a sheet is printed: the page shows the sheet alone. */
const PRINTING = 'printing-report';
/** Time for charts to measure the sheet's width before the print dialog opens (ms). */
const SETTLE = 200;

/**
 * What it holds, printed on A4 or saved as PDF through the browser's own dialog (XY3's report,
 * RM3's tax papers): drawn off screen at the paper's width, dark on white whatever the app's theme.
 * `onDone` once the dialog closes, when the caller takes it away, so printing anything else is as
 * before.
 */
export function PrintSheet({
  label,
  landscape = false,
  onDone,
  children,
}: {
  label: string;
  landscape?: boolean;
  onDone: () => void;
  children: ReactNode;
}) {
  useEffect(() => {
    document.body.classList.add(PRINTING);
    window.addEventListener('afterprint', onDone, { once: true });
    const timer = window.setTimeout(() => {
      window.print();
    }, SETTLE);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('afterprint', onDone);
      document.body.classList.remove(PRINTING);
    };
  }, [onDone]);

  return createPortal(
    <article
      className={`${styles.report} ${landscape ? styles.wide : ''}`}
      data-theme="light"
      aria-label={label}
    >
      {/* The paper's size only while the sheet is up. */}
      <style>{`@page { size: A4 ${landscape ? 'landscape' : 'portrait'}; margin: 12mm; }`}</style>
      {children}
    </article>,
    document.body,
  );
}
