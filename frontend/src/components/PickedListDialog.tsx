import { useUiStore } from '../store/uiStore.ts';
import { NameDialog } from './NameDialog.tsx';
import { pickedNames } from './pickedNames.ts';
import { usePresence } from './usePresence.ts';
import { useWatchlistEditor } from './useWatchlistEditor.ts';

/** A new watchlist of the symbols picked in a list (WV3), shown in the side panel from then on. */
export function PickedListDialog() {
  const symbols = useUiStore((s) => (s.modal === 'pickedList' ? s.pickedSymbols : null));
  const { shown, attrs, key } = usePresence(symbols);
  return shown === null ? null : <Opened key={key} symbols={shown} attrs={attrs} />;
}

function Opened({
  symbols,
  attrs,
}: {
  symbols: readonly string[];
  attrs: ReturnType<typeof usePresence>['attrs'];
}) {
  const { create } = useWatchlistEditor();
  return (
    <NameDialog
      title={`Create a watchlist of ${pickedNames(symbols)}`}
      label="List name"
      initial=""
      submitLabel="Create list"
      attrs={attrs}
      onSubmit={async (name) => {
        const problem = await create(name, [...symbols]);
        if (problem === null)
          useUiStore.getState().showToast(`Created ${name} with ${pickedNames(symbols)}`);
        return problem;
      }}
      onClose={() => {
        useUiStore.getState().closeModal('pickedList');
      }}
    />
  );
}
