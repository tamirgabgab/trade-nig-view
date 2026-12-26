import type { ReactNode, SyntheticEvent } from 'react';

import type { Address, Fact } from '../api/explain.ts';
import { openExplain, useExplainStore } from '../store/explainStore.ts';

/**
 * A number that says where it comes from (WV8, ADR 0273): Alt+click on it, or in Explain mode a
 * click or Enter, opens the window. It takes the click before what it lies in does (a row that
 * charts its symbol, a button). `value` null: there is no number to explain.
 */
export function Explained({
  of,
  value,
  children,
}: {
  of: Address | Fact | undefined;
  value: number | null | undefined;
  children: ReactNode;
}) {
  const mode = useExplainStore((s) => s.mode);
  if (of === undefined || value == null) return children;
  const open = (e: SyntheticEvent<HTMLElement>) => {
    e.preventDefault();
    e.stopPropagation();
    openExplain({ of, value, opener: e.currentTarget });
  };
  return (
    <span
      data-explained=""
      onClickCapture={(e) => {
        if (mode || e.altKey) open(e);
      }}
      {...(mode && {
        role: 'button',
        tabIndex: 0,
        'aria-haspopup': 'dialog',
        onKeyDown: (e) => {
          if ((e.key === 'Enter' || e.key === ' ') && !e.ctrlKey && !e.metaKey) open(e);
        },
      })}
    >
      {children}
    </span>
  );
}
