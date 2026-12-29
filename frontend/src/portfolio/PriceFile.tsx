import { useEffect, useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  fileBase64,
  previewPrices,
  useSetPriceDays,
  type LedgerCurrency,
  type PriceFilePreview,
} from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import confirm from '../components/ConfirmDialog.module.css';
import { format, plural } from '../components/formatNumber.ts';
import planner from '../planner/Planner.module.css';
import { unitPrice } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { removeWithUndo } from './removeWithUndo.ts';

/** The preview shows this many rows, the ones to look at first (every price is saved). */
const SHOWN = 200;

interface Asked {
  content: string;
  day_column: string | null;
  price_column: string | null;
  day_first: boolean;
  /** Null: not said yet. A file does not say its unit, and a wrong one is a hundred times off. */
  agorot: boolean | null;
}
type Row = PriceFilePreview['rows'][number];
type Readable = Row & { day: string; price: number };

const readable = (r: Row): r is Readable => r.day !== null && r.price !== null;
const said = (r: Row) =>
  r.error !== null
    ? datesIn(`Skipped: ${r.error}`)
    : r.before === null
      ? 'New'
      : r.before === r.price
        ? 'The same'
        : 'Changes';
/** What to look at first: the rows skipped, the prices that change, the rest as in the file. */
const weight = (r: Row) =>
  r.error !== null ? 0 : r.before !== null && r.before !== r.price ? 1 : 2;

/** What a price far from the known ones may mean; `times`: how many times them it is. */
function farText(times: number, currency: LedgerCurrency, agorot: boolean | null): string {
  const about =
    times >= 1
      ? `about ${format(times, 'count')} times`
      : `about 1/${format(1 / times, 'count')} of`;
  const unit =
    currency !== 'ILS'
      ? 'Is it this security’s file?'
      : times >= 1 && agorot !== true
        ? 'Is the file in agorot?'
        : times < 1 && agorot === true
          ? 'Is the file in shekels?'
          : 'Is it this security’s file?';
  return `These prices are ${about} the ones known. ${unit}`;
}

/** The prices of a holding with no bars, from a CSV (DH3): its two columns, its unit, what is new,
 *  what changes and what is skipped, then all of it at once, with Undo. */
export function PriceFile({
  symbol,
  currency,
  onBack,
  onSaved,
}: {
  symbol: string;
  currency: LedgerCurrency;
  onBack: () => void;
  onSaved: () => void;
}) {
  const [asked, setAsked] = useState<Asked | null>(null);
  const [read, setRead] = useState<{ of: Asked; preview: PriceFilePreview } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const save = useSetPriceDays();
  const first = useRef<HTMLInputElement>(null);

  useEffect(() => {
    first.current?.focus();
  }, []);
  useEffect(() => {
    if (asked === null) return;
    let live = true;
    previewPrices(symbol, asked)
      .then((preview) => {
        if (!live) return;
        setRead({ of: asked, preview });
        setProblem(null);
      })
      .catch((e: unknown) => {
        if (live) setProblem(errorText(e));
      });
    return () => {
      live = false;
    };
  }, [asked, symbol]);

  const change = (part: Partial<Asked>) => {
    if (asked !== null) setAsked({ ...asked, ...part });
  };
  const preview = asked === null ? null : (read?.preview ?? null);
  const good = (preview?.rows ?? []).filter(readable);
  const skipped = (preview?.rows.length ?? 0) - good.length;
  const changed = good.filter((r) => r.before !== null && r.before !== r.price);
  const fresh = good.filter((r) => r.before === null);
  const toSave = [...fresh, ...changed];
  const unsaid = currency === 'ILS' && asked?.agorot === null;
  const column = (label: string, value: string | null, set: (header: string) => void) => (
    <label className={styles.field}>
      {label}
      <select
        dir="auto"
        value={value ?? ''}
        onChange={(e) => {
          set(e.target.value);
        }}
      >
        {value === null && <option value="">Pick one…</option>}
        {(preview?.headers ?? []).map((h) => (
          <option key={h}>{h}</option>
        ))}
      </select>
    </label>
  );

  return (
    <form
      className={styles.form}
      onSubmit={(event) => {
        event.preventDefault();
        const days = toSave.map(({ day, price }) => ({ day, price }));
        const was = toSave.map(({ day, before }) => ({ day, price: before }));
        removeWithUndo(
          `${plural(days.length, 'price')} of ${symbol} saved`,
          () => save.mutateAsync({ symbol, days }).then(onSaved),
          () => save.mutateAsync({ symbol, days: was }),
        );
      }}
    >
      <label className={`${styles.field} ${styles.wide}`}>
        CSV file with a date and a price in each row (save an Excel file as CSV first)
        <input
          ref={first}
          type="file"
          accept=".csv,.txt,text/csv"
          onChange={(e) => {
            const picked = e.target.files?.[0];
            if (picked === undefined) return;
            void fileBase64(picked).then((content) => {
              setRead(null);
              setAsked({
                content,
                day_column: null,
                price_column: null,
                day_first: true,
                agorot: null,
              });
            });
          }}
        />
      </label>
      {preview !== null && asked !== null && (
        <>
          {column('Date column', preview.day_column, (day_column) => {
            change({ day_column });
          })}
          {column('Price column', preview.price_column, (price_column) => {
            change({ price_column });
          })}
          <label className={styles.field}>
            <span>
              <input
                type="checkbox"
                checked={asked.day_first}
                onChange={(e) => {
                  change({ day_first: e.target.checked });
                }}
              />{' '}
              Day first (dd/mm/yyyy)
            </span>
          </label>
          {currency === 'ILS' && (
            <div className={styles.field} role="radiogroup" aria-labelledby="price-unit">
              <span id="price-unit">The file’s prices are in</span>
              {[
                { label: 'Shekels', agorot: false },
                { label: 'Agorot', agorot: true },
              ].map(({ label, agorot }) => (
                <label key={label}>
                  <input
                    type="radio"
                    name="price-unit"
                    checked={asked.agorot === agorot}
                    onChange={() => {
                      change({ agorot });
                    }}
                  />{' '}
                  {label}
                </label>
              ))}
            </div>
          )}
          {preview.times !== null && (
            <p className={`${styles.warning} ${styles.wide}`} role="status">
              {farText(preview.times, currency, asked.agorot)}
            </p>
          )}
          {preview.problem !== null ? (
            <p className={`${styles.warning} ${styles.wide}`}>{preview.problem}</p>
          ) : (
            <p className={`${styles.note} ${styles.wide}`}>
              {format(fresh.length, 'count')} new, {format(changed.length, 'count')} that replace a
              price of the same day, {format(good.length - toSave.length, 'count')} the same,{' '}
              {format(skipped, 'count')} skipped.
            </p>
          )}
          <div className={`${styles.wide} ${styles.preview}`}>
            <table className={planner.table} aria-label="Prices in the file">
              <thead>
                <tr>
                  <th scope="col">Line</th>
                  <th scope="col">Date</th>
                  <th scope="col" className={styles.num}>
                    Price
                  </th>
                  <th scope="col" className={styles.num}>
                    Now
                  </th>
                  <th scope="col">What happens</th>
                </tr>
              </thead>
              <tbody>
                {[...preview.rows]
                  .sort((a, b) => weight(a) - weight(b))
                  .slice(0, SHOWN)
                  .map((r) => (
                    <tr key={r.line} className={r.error === null ? undefined : styles.skipped}>
                      <td>{format(r.line, 'count')}</td>
                      <td>{r.day === null ? '' : formatDay(r.day)}</td>
                      <td className={styles.num}>
                        {r.price === null ? '' : unitPrice(r.price, currency)}
                      </td>
                      <td className={styles.num}>
                        {r.before === null ? '' : unitPrice(r.before, currency)}
                      </td>
                      <td dir="auto">{said(r)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          {preview.rows.length > SHOWN && (
            <p className={`${styles.note} ${styles.wide}`}>
              The first {format(SHOWN, 'count')} of {format(preview.rows.length, 'count')} rows, the
              skipped and the changed ones before the rest. All of them are saved.
            </p>
          )}
        </>
      )}
      {problem !== null && (
        <p className={`${styles.error} ${styles.wide}`} role="alert">
          {problem}
        </p>
      )}
      <div className={`${confirm.actions} ${styles.wide}`}>
        <Button onClick={onBack}>Back</Button>
        <Button
          variant="primary"
          type="submit"
          disabled={read?.of !== asked || toSave.length === 0 || unsaid || save.isPending}
          title={unsaid ? 'Say first whether the file is in shekels or in agorot' : undefined}
        >
          {`Save ${plural(toSave.length, 'price')}`}
        </Button>
      </div>
    </form>
  );
}
