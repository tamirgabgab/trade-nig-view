import type { KeyboardEvent, ReactNode } from 'react';

import styles from './Tabs.module.css';

/**
 * A tab strip (UX9, WAI-ARIA tabs with automatic activation): one Tab stop, on the selected tab;
 * ←/→ select the previous or next tab (wrapping), Home/End the first and last. Each tab controls
 * the one panel `tabPanel(id, value)` describes (or, with `perTab`, each tab's own).
 */
export function Tabs<T extends string>({
  id,
  label,
  tabs,
  value,
  onChange,
  perTab = false,
  className = styles.tabs,
  tabClassName = styles.tab,
}: {
  /** Prefix of the tabs' and the panel's ids. */
  id: string;
  label: string;
  tabs: readonly (readonly [T, ReactNode])[];
  value: T;
  onChange: (tab: T) => void;
  /** Every tab has a panel of its own (kept mounted, hidden), not one shared panel. */
  perTab?: boolean;
  className?: string | undefined;
  tabClassName?: string | undefined;
}) {
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const at = tabs.findIndex(([each]) => each === value);
    const to =
      event.key === 'ArrowRight'
        ? (at + 1) % tabs.length
        : event.key === 'ArrowLeft'
          ? (at + tabs.length - 1) % tabs.length
          : event.key === 'Home'
            ? 0
            : event.key === 'End'
              ? tabs.length - 1
              : null;
    const next = to === null ? undefined : tabs[to];
    if (to === null || next === undefined) return;
    event.preventDefault();
    onChange(next[0]);
    event.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]')[to]?.focus();
  };
  return (
    <div className={className} role="tablist" aria-label={label} onKeyDown={onKeyDown}>
      {tabs.map(([tab, name]) => (
        <button
          key={tab}
          type="button"
          role="tab"
          id={`${id}-tab-${tab}`}
          aria-selected={tab === value}
          aria-controls={perTab ? `${id}-panel-${tab}` : `${id}-panel`}
          tabIndex={tab === value ? 0 : -1}
          className={tabClassName}
          onClick={() => {
            onChange(tab);
          }}
        >
          {name}
        </button>
      ))}
    </div>
  );
}
