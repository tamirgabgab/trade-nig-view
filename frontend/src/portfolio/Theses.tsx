import { useState } from 'react';
import { createPortal } from 'react-dom';

import { useLedgerTheses } from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { amountsIn } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import planner from '../planner/Planner.module.css';
import { onPhone } from '../store/onPhone.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Failed } from './Failed.tsx';
import styles from './Portfolio.module.css';
import { ThesisActions } from './ThesisActions.tsx';
import { ThesisDialog } from './ThesisDialog.tsx';

/**
 * Why each symbol was bought, what would make the user sell it, and when to look at that again
 * (RM9, ADR 0242): every symbol held in a real account, with a thesis or without, and the ones
 * written for a symbol not held. Offered, never required. No Claude tool reads them.
 */
export function Theses() {
  const months = useSettingsStore((s) => s.portfolio.thesis_months);
  const { data, error } = useLedgerTheses(months);
  const [writing, setWriting] = useState(false);
  const today = localToday();
  if (error !== null) {
    return <Failed error={error} />;
  }
  if (data === undefined) return null;
  if (onPhone() && data.symbols.every((s) => s.versions.length === 0)) return null; // none to read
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
                      <ThesisActions row={row} nextReview={data.next_review} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <Button
        data-edits=""
        size="sm"
        onClick={() => {
          setWriting(true);
        }}
      >
        Write a thesis of another symbol
      </Button>
      {writing &&
        createPortal(
          <ThesisDialog
            row={null}
            review={data.next_review}
            onClose={() => {
              setWriting(false);
            }}
          />,
          document.body,
        )}
    </section>
  );
}
