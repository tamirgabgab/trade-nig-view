import { Trash2 } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import { errorText } from '../api/client.ts';
import { useDeleteThesis, useWriteThesis, type LedgerTheses } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { IconButton } from '../components/IconButton.tsx';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Portfolio.module.css';
import { ThesisDialog } from './ThesisDialog.tsx';

const failed = {
  onError: (e: Error) => {
    useUiStore.getState().showError(errorText(e));
  },
};

/** What can be done with a symbol's thesis (RM9), in the Theses table and on the symbol's page
 *  (WV7): it still holds, write or edit it, delete it. */
export function ThesisActions({
  row,
  nextReview,
}: {
  row: LedgerTheses['symbols'][number];
  nextReview: string;
}) {
  const write = useWriteThesis();
  const remove = useDeleteThesis();
  const [open, setOpen] = useState(false);
  const { symbol } = row;
  const now = row.versions[0];
  return (
    <div data-edits="" className={styles.rowActions}>
      {now !== undefined && (
        <Button
          size="sm"
          aria-label={`The thesis of ${symbol} still holds`}
          disabled={write.isPending}
          onClick={() => {
            const { why, sell_when } = now;
            write.mutate(
              { symbol, thesis: { why, sell_when } },
              {
                ...failed,
                onSuccess: () => {
                  useUiStore
                    .getState()
                    .showToast(`${symbol}: look at it again on ${formatDay(nextReview)}`);
                },
              },
            );
          }}
        >
          Still holds
        </Button>
      )}
      <Button
        size="sm"
        aria-label={`${now === undefined ? 'Write' : 'Edit'} the thesis of ${symbol}`}
        onClick={() => {
          setOpen(true);
        }}
      >
        {now === undefined ? 'Write' : 'Edit'}
      </Button>
      {now !== undefined && (
        <IconButton
          label={`Delete the thesis of ${symbol}`}
          icon={<Trash2 size={14} />}
          onClick={() => {
            useUiStore.getState().setAsk({
              title: `Delete the thesis of ${symbol}`,
              message: `Delete the thesis of ${symbol} with its earlier versions? This cannot be undone.`,
              confirmLabel: 'Delete thesis',
              run: () => {
                remove.mutate(symbol, failed);
              },
            });
          }}
        />
      )}
      {open &&
        createPortal(
          <ThesisDialog
            row={row}
            review={nextReview}
            onClose={() => {
              setOpen(false);
            }}
          />,
          document.body,
        )}
    </div>
  );
}
