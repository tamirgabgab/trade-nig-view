import { Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import {
  useDeletePrice,
  useLedgerPrices,
  useSetPrice,
  type LedgerCurrency,
} from '../api/ledger.ts';
import { DateField } from '../components/DateField.tsx';
import { formatDay } from '../components/calendar.ts';
import { localToday } from '../components/lessonsView.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { IconButton } from '../components/IconButton.tsx';
import { ModalShell } from '../components/ModalShell.tsx';
import planner from '../planner/Planner.module.css';
import { unitPrice } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { PriceFile } from './PriceFile.tsx';
import styles from './Portfolio.module.css';

/**
 * The prices the user types for a holding with no bars (XY13, the answer 9): one a date, carried
 * to the next; with none the holding counts at its cost. Many at once come from a file (DH3).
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
  const [fromFile, setFromFile] = useState(false);
  const back = () => {
    setFromFile(false);
  };
  // Back from the file its button is gone, and with it the focus the dialog's Esc and Tab need.
  useEffect(() => {
    if (!fromFile) first.current?.focus();
  }, [fromFile]);

  return (
    <ModalShell
      title={`Prices of ${symbol}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#your-own-prices"
      className={fromFile ? styles.dialog : undefined}
    >
      {fromFile ? (
        <PriceFile symbol={symbol} currency={currency} onBack={back} onSaved={back} />
      ) : (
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
          <div className={styles.field}>
            <span>Date</span>
            <DateField label="Date" value={day} onChange={setDay} />
          </div>
          <label className={styles.field}>
            Price ({currency})
            <input
              ref={first}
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
          <Failed error={error} wide />
          <div className={`${confirm.actions} ${styles.wide}`}>
            <Button onClick={onClose}>Close</Button>
            <Button
              onClick={() => {
                setFromFile(true);
              }}
            >
              From a CSV file…
            </Button>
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
                    <td>{formatDay(r.day)}</td>
                    <td className={styles.num}>{unitPrice(r.price, currency)}</td>
                    <td>
                      <IconButton
                        label={`Remove the price of ${formatDay(r.day)}`}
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
      )}
    </ModalShell>
  );
}
