import { Fragment, type KeyboardEvent, type ReactNode } from 'react';

import styles from './Tabs.module.css';

/**
 * A tab strip (UX9, WAI-ARIA tabs with automatic activation): one Tab stop, on the selected tab;
 * ←/→ select the previous or next tab (wrapping), Home/End the first and last. Each tab controls
 * the one panel `tabPanel(id, value)` describes (or, with `perTab`, each tab's own). A vertical
 * list (Settings' sections) takes ↑/↓ instead of ←/→.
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
  groups,
  groupClassName = styles.group,
  vertical = false,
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
  /** A group's first tab → the group's name, drawn before it (FL1, ADR 0245). For the eye only: a
   *  tablist holds tabs alone. */
  groups?: Partial<Record<T, string>>;
  groupClassName?: string | undefined;
  vertical?: boolean;
}) {
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const at = tabs.findIndex(([each]) => each === value);
    const n = tabs.length;
    const [next_, previous] = vertical ? ['ArrowDown', 'ArrowUp'] : ['ArrowRight', 'ArrowLeft'];
    const to = { [next_]: (at + 1) % n, [previous]: (at + n - 1) % n, Home: 0, End: n - 1 }[
      event.key
    ];
    const next = to === undefined ? undefined : tabs[to];
    if (to === undefined || next === undefined) return;
    event.preventDefault();
    onChange(next[0]);
    event.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]')[to]?.focus();
  };
  return (
    <div
      className={className}
      role="tablist"
      aria-label={label}
      aria-orientation={vertical ? 'vertical' : undefined}
      onKeyDown={onKeyDown}
    >
      {tabs.map(([tab, name]) => (
        <Fragment key={tab}>
          {groups?.[tab] !== undefined && (
            <span className={groupClassName} aria-hidden="true">
              {groups[tab]}
            </span>
          )}
          <button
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
        </Fragment>
      ))}
    </div>
  );
}
