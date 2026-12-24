import { Trash2 } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import { errorText } from '../api/client.ts';
import {
  useDeleteThesis,
  useLedgerTheses,
  useWriteThesis,
  type LedgerTheses,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { amountsIn } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { localToday } from '../components/lessonsView.ts';
import planner from '../planner/Planner.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Failed } from './Failed.tsx';
import styles from './Portfolio.module.css';
import { ThesisDialog } from './ThesisDialog.tsx';

type Row = LedgerTheses['symbols'][number];

/**
 * Why each symbol was bought, what would make the user sell it, and when to look at that again
 * (RM9, ADR 0242): every symbol held in a real account, with a thesis or without, and the ones
 * written for a symbol not held. Offered, never required. No Claude tool reads them.
 */
export function Theses() {
  const months = useSettingsStore((s) => s.portfolio.thesis_months);
  const { data, error } = useLedgerTheses(months);
  const write = useWriteThesis();
  const remove = useDeleteThesis();
  // null: a symbol not in the table.
  const [open, setOpen] = useState<{ row: Row | null } | null>(null);
  const showToast = useUiStore((s) => s.showToast);
  const today = localToday();
  if (error !== null) {
    return <Failed error={error} />;
  }
  if (data === undefined) return null;
  const failed = {
    onError: (e: Error) => {
      useUiStore.getState().showError(errorText(e));
    },
  };
  const askDelete = (symbol: string) => {
    useUiStore.getState().setAsk({
      title: `Delete the thesis of ${symbol}`,
      message: `Delete the thesis of ${symbol} with its earlier versions? This cannot be undone.`,
      confirmLabel: 'Delete thesis',
      run: () => {
        remove.mutate(symbol, failed);
      },
    });
  };
  const stillHolds = (symbol: string, { why, sell_when }: Row['versions'][number]) => {
    write.mutate(
      { symbol, thesis: { why, sell_when } },
      {
        ...failed,
        onSuccess: () => {
          showToast(`${symbol}: look at it again on ${formatDay(data.next_review)}`);
        },
      },
    );
  };
  return (
    <section className={styles.section} aria-label="Theses">
      <h2 className={styles.heading}>Theses</h2>
      <p className={styles.note}>
        Why you bought each symbol and what would make you sell it, in your words: before the price
        moves is the time to write it. On its day Today asks whether it still holds. Claude does not
        read it.
      </p>
      {data.symbols.length > 0 && (
        <div className={styles.preview}>
          <table className={planner.table} aria-label="Theses">
            <thead>
              <tr>
                <th scope="col">Symbol</th>
                <th scope="col">Why I bought it</th>
                <th scope="col">What would make me sell</th>
                <th scope="col">Written</th>
                <th scope="col">Look again</th>
                <td />
              </tr>
            </thead>
            <tbody>
              {data.symbols.map((row) => {
                const now = row.versions[0];
                const first = row.versions.at(-1);
                return (
                  <tr key={row.symbol}>
                    <th scope="row">
                      {row.symbol} {!row.held && <Badge>Not held</Badge>}
                    </th>
                    {now === undefined ? (
                      <td colSpan={4}>None written</td>
                    ) : (
                      <>
                        <td dir="auto">{amountsIn(now.why)}</td>
                        <td dir="auto">{now.sell_when === '' ? '—' : amountsIn(now.sell_when)}</td>
                        <td>
                          {formatDay(now.written)}{' '}
                          {row.bought !== null && (first?.written ?? '') > row.bought && (
                            <Badge title={`The first buy was on ${formatDay(row.bought)}`}>
                              After the buy
                            </Badge>
                          )}
                        </td>
                        <td>
                          {formatDay(now.review)}{' '}
                          {row.held && now.review <= today && <Badge tone="warning">Due</Badge>}
                        </td>
                      </>
                    )}
                    <td>
                      <div className={styles.rowActions}>
                        {now !== undefined && (
                          <Button
                            size="sm"
                            aria-label={`The thesis of ${row.symbol} still holds`}
                            disabled={write.isPending}
                            onClick={() => {
                              stillHolds(row.symbol, now);
                            }}
                          >
                            Still holds
                          </Button>
                        )}
                        <Button
                          size="sm"
                          aria-label={`${now === undefined ? 'Write' : 'Edit'} the thesis of ${row.symbol}`}
                          onClick={() => {
                            setOpen({ row });
                          }}
                        >
                          {now === undefined ? 'Write' : 'Edit'}
                        </Button>
                        {now !== undefined && (
                          <IconButton
                            label={`Delete the thesis of ${row.symbol}`}
                            icon={<Trash2 size={14} />}
                            onClick={() => {
                              askDelete(row.symbol);
                            }}
                          />
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <Button
        size="sm"
        onClick={() => {
          setOpen({ row: null });
        }}
      >
        Write a thesis of another symbol
      </Button>
      {open !== null &&
        createPortal(
          <ThesisDialog
            row={open.row}
            review={data.next_review}
            onClose={() => {
              setOpen(null);
            }}
          />,
          document.body,
        )}
    </section>
  );
}
