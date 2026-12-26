import { X } from 'lucide-react';
import { useState } from 'react';

import { MAX_COMPARE, useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { activateChart, useWorkspaceStore } from '../store/workspaceStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import { Button } from './Button.tsx';
import { format } from './formatNumber.ts';
import { IconButton } from './IconButton.tsx';
import { pickedNames } from './pickedNames.ts';
import styles from './Picks.module.css';
import { useMenuButton } from './useMenuButton.ts';
import type { RowPicks } from './useRowPicks.ts';
import { useWatchlistEditor } from './useWatchlistEditor.ts';
import { WallButton } from './WallButton.tsx';

/** The chart's symbol against `symbols` alone, on the chart; Undo brings the earlier lines back. */
function compareWith(symbols: readonly string[]): void {
  const { compare, scaleMode, setCompare, symbol } = useChartStore.getState();
  const chart = useWorkspaceStore.getState().active;
  const ui = useUiStore.getState();
  setCompare(symbols);
  ui.setView('chart');
  ui.showToast(`Comparing ${pickedNames([symbol])} with ${pickedNames(symbols)}`, () => {
    activateChart(chart); // another may be the active one since, or this one closed
    if (useWorkspaceStore.getState().active !== chart) return;
    useChartStore.setState((s) => ({ compare: compare.filter((c) => c !== s.symbol), scaleMode }));
  });
}

/**
 * What to do with the rows picked in a list (WV3, ADR 0263), under it: compare them with the
 * chart's symbol, add them to a watchlist, create an alert on each, see them alone on the wall of
 * charts (WV4). They stay picked after it.
 */
export function PickBar({ picks }: { picks: RowPicks }) {
  return picks.symbols.length === 0 ? null : <Bar picks={picks} />;
}

function Bar({ picks: { symbols, clear } }: { picks: RowPicks }) {
  const charted = useChartStore((s) => s.symbol);
  const lock = useUiStore((s) => s.scaleLock);
  const openPicked = useUiStore((s) => s.openPicked);
  const editor = useWatchlistEditor();
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const others = symbols.filter((s) => s !== charted);
  const noCompare =
    others.length === 0
      ? `${pickedNames([charted])} is the chart's symbol: pick another`
      : others.length > MAX_COMPARE
        ? `${String(MAX_COMPARE)} compared symbols at most`
        : lock;
  // The bar goes with the selection: the focus goes to the first row that was picked.
  const leave = (at: HTMLElement) => {
    const row = at
      .closest('[role="toolbar"]')
      ?.parentElement?.querySelector<HTMLElement>('[data-picked]');
    clear();
    (row?.matches('[tabindex]') ? row : row?.querySelector<HTMLElement>('button, input'))?.focus();
  };
  // In the window's frame: what scrolls around the bar would cut a menu of its own.
  const [at, setAt] = useState({ left: 0, top: 0 });
  return (
    <div className={styles.bar} role="toolbar" aria-label="Selected symbols">
      <span className={styles.count} role="status">
        {format(symbols.length, 'count')}
        <span className={styles.word}> selected</span>
      </span>
      <Button
        size="sm"
        disabled={noCompare !== null}
        title={noCompare ?? `Compare with ${pickedNames([charted])} on the chart`}
        onClick={() => {
          compareWith(others);
        }}
      >
        Compare
      </Button>
      <div ref={wrapperRef}>
        <Button
          size="sm"
          aria-haspopup="menu"
          aria-expanded={open}
          aria-controls={open ? menuId : undefined}
          onClick={(event) => {
            const { left, bottom } = event.currentTarget.getBoundingClientRect();
            setAt({ left, top: bottom });
            setOpen(!open);
          }}
        >
          Add to…
        </Button>
        {menu.shown && (
          <ActionMenu
            key={menu.key}
            id={menuId}
            label="Add to a watchlist"
            attrs={menu.attrs}
            anchor={wrapperRef}
            onClose={close}
            style={{ position: 'fixed', ...at }}
            items={[
              ...editor.own.map((list) => {
                const held = new Set(list.sections.flatMap((s) => s.symbols));
                const all = symbols.every((s) => held.has(s));
                return {
                  label: list.name,
                  ...(all && { disabled: true, hint: 'already there' }),
                  onSelect: () => {
                    editor.add(list.name, symbols);
                  },
                };
              }),
              {
                label: 'New watchlist…',
                divider: true,
                onSelect: () => {
                  openPicked('pickedList', symbols);
                },
              },
            ]}
          />
        )}
      </div>
      <Button
        size="sm"
        title="Create an alert on each"
        aria-haspopup="dialog"
        onClick={() => {
          openPicked('pickedAlerts', symbols);
        }}
      >
        Alerts…
      </Button>
      <WallButton icon source={{ kind: 'symbols', name: 'Selected symbols', symbols }} />
      <IconButton
        label="Clear the selection"
        icon={<X size={14} />}
        onClick={(event) => {
          leave(event.currentTarget);
        }}
      />
    </div>
  );
}
