import { Trash2 } from 'lucide-react';
import { useRef, useState } from 'react';

import {
  useDeletePrice,
  useLedgerPrices,
  useSetPrice,
  type LedgerCurrency,
} from '../api/ledger.ts';
import { localToday } from '../components/lessonsView.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { IconButton } from '../components/IconButton.tsx';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import planner from '../planner/Planner.module.css';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

/**
 * The prices the user types for a holding with no bars (XY13, the answer 9): one a date, carried
 * to the next; with none the holding counts at its cost.
 */
export function PricesDialog({
  symbol,
  currency,
  onClose,
}: {
  symbol: string;
  currency: LedgerCurrency;
  onClose: () => void;
}) {
  const prices = useLedgerPrices();
  const setPrice = useSetPrice();
  const deletePrice = useDeletePrice();
  const [day, setDay] = useState(localToday());
  const [price, setPriceText] = useState('');
  const first = useRef<HTMLInputElement>(null);
  const rows = prices.data?.[symbol] ?? [];
  const error = setPrice.error ?? deletePrice.error;

  return (
    <ModalShell
      title={`Prices of ${symbol}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#your-own-prices"
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          setPrice.mutate(
            { symbol, price: { day, price: Number(price) } },
            {
              onSuccess: () => {
                setPriceText('');
              },
            },
          );
        }}
      >
        <p className={`${styles.note} ${styles.wide}`}>
          {symbol} has no bars in ChartLab: its value uses these prices, each carried to the next.
        </p>
        <label className={styles.field}>
          Date
          <input
            ref={first}
            className={shell.input}
            type="date"
            value={day}
            required
            onChange={(e) => {
              setDay(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Price ({currency})
          <input
            className={shell.input}
            type="number"
            min={0}
            step="any"
            value={price}
            required
            onChange={(e) => {
              setPriceText(e.target.value);
            }}
          />
        </label>
        {error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {error.message}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Close</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={setPrice.isPending || !(Number(price) > 0)}
          >
            Add price
          </Button>
        </div>
        {rows.length > 0 && (
          <table className={`${planner.table} ${styles.wide}`} aria-label={`Prices of ${symbol}`}>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col" className={styles.num}>
                  Price
                </th>
                <th scope="col">
                  <span className="visually-hidden">Remove</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((r) => (
                <tr key={r.day}>
                  <td>{r.day}</td>
                  <td className={styles.num}>{money(r.price, currency)}</td>
                  <td>
                    <IconButton
                      label={`Remove the price of ${r.day}`}
                      onClick={() => {
                        deletePrice.mutate({ symbol, day: r.day });
                      }}
                      icon={<Trash2 size={16} />}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </form>
    </ModalShell>
  );
}
