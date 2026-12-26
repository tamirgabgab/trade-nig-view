import { useSymbolNotes } from '../api/symbolNotes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { replayedSymbol, useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { activateChart, setGrid, shownCharts, useWorkspaceStore } from '../store/workspaceStore.ts';
import type { MenuItem } from './ActionMenu.tsx';
import { copyText } from './copyText.ts';
import { symbolName } from './symbolName.ts';
import { useWatchlistEditor } from './useWatchlistEditor.ts';
import { addSymbol } from './watchlistEdit.ts';

const AFTER_REPLAY = { disabled: true, hint: 'after the replay' };

/** Chart `symbol`, in the chart at `slot` when one is given. */
function chart(symbol: string, slot?: number): void {
  if (slot !== undefined) activateChart(slot);
  useChartStore.getState().setSymbol(symbol);
  useUiStore.getState().setView('chart');
}

/**
 * What can be done with a symbol wherever it is listed (FL1, ADR 0245): the whole of the symbol
 * menu, and the first items of a watchlist row's.
 */
export function useSymbolItems(): (symbol: string) => MenuItem[] {
  const workspace = useWorkspaceStore();
  const replayed = useReplayStore(replayedSymbol);
  const openModal = useUiStore((s) => s.openModal);
  const showToast = useUiStore((s) => s.showToast);
  const notes = useSymbolNotes().data;
  const editor = useWatchlistEditor();

  return (symbol) => {
    const name = symbolName(symbol);
    // The grid and the active chart wait during a replay.
    const wait = replayed === null ? {} : AFTER_REPLAY;
    // With the symbol shared by the charts, every one of them would take it.
    const others: MenuItem[] = workspace.sync.symbol
      ? []
      : workspace.grid === '1x1'
        ? [
            {
              label: 'Open beside the chart',
              ...wait,
              onSelect: () => {
                setGrid('1x2');
                chart(symbol, 1);
              },
            },
          ]
        : workspace.charts.slice(0, shownCharts(workspace)).flatMap((other, i) =>
            other === null || i === workspace.active
              ? []
              : [
                  {
                    label: `Open in chart ${String(i + 1)} (${symbolName(other.chart.symbol)})`,
                    ...wait,
                    onSelect: () => {
                      chart(symbol, i);
                    },
                  },
                ],
          );
    const list = editor.readOnly ? undefined : editor.active;
    const listed = list?.sections.some((s) => s.symbols.includes(symbol)) === true;
    return [
      {
        label: 'Open on the chart',
        onSelect: () => {
          chart(symbol);
        },
      },
      ...others,
      {
        label: 'Open its page',
        // It would say what came after the bar shown (WV7).
        ...(replayed === symbol ? AFTER_REPLAY : {}),
        onSelect: () => {
          useUiStore.getState().openPage('symbol', symbol);
        },
      },
      {
        label: 'Create alert…',
        divider: true,
        onSelect: () => {
          openModal('alert', symbol);
        },
      },
      {
        label: notes?.has(symbol) === true ? 'Edit note…' : 'Add note…',
        onSelect: () => {
          openModal('symbolNote', symbol);
        },
      },
      ...(list === undefined || listed
        ? []
        : [
            {
              label: `Add to ${list.name}`,
              onSelect: () => {
                editor.edit((sections) => addSymbol(sections, symbol));
                showToast(`Added ${name} to ${list.name}`);
              },
            },
          ]),
      {
        label: `Copy ${name}`,
        onSelect: () => {
          void copyText(name);
        },
      },
    ];
  };
}
