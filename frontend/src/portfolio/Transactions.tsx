import { Pencil, Trash2 } from 'lucide-react';
import { Fragment, useState } from 'react';

import type { LedgerKind, LedgerTransaction } from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { amountsIn, format, plural } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { byYear, FOLD_FROM } from '../planner/byYear.ts';
import planner from '../planner/Planner.module.css';
import { YearRow } from '../planner/YearRow.tsx';
import { ExportButtons } from './ExportButtons.tsx';
import { transactionsTable } from './ledgerTables.ts';
import { KIND_LABELS, KINDS, money, transactionName, unitPrice } from './ledgerView.ts';
import styles from './Portfolio.module.css';

const HEADERS = ['Account', 'Kind', 'Symbol'];
const NUMBERS = ['Units', 'Price', 'Amount', 'Commission', 'Tax'];
const COLUMNS = HEADERS.length + NUMBERS.length + 3;

/** The ledger's transactions, newest first, in a row a year (UI2): the newest year is open, and
 *  with a symbol or a kind picked every year that has one. */
export function Transactions({
  rows,
  accountOf,
  onEdit,
  onDelete,
}: {
  rows: readonly LedgerTransaction[];
  accountOf: (id: number) => string;
  onEdit: (t: LedgerTransaction) => void;
  onDelete: (t: LedgerTransaction) => void;
}) {
  const [pickedSymbol, setSymbol] = useState('');
  const [pickedKind, setKind] = useState<LedgerKind | ''>('');
  /** The years that are not as they start. */
  const [turned, setTurned] = useState<string[]>([]);
  const symbols = [...new Set(rows.flatMap((t) => t.symbol ?? []))].sort();
  const kinds = KINDS.filter((k) => rows.some((t) => t.kind === k));
  // What was picked in another account's rows, or whose last row is deleted, is no longer asked.
  const symbol = symbols.includes(pickedSymbol) ? pickedSymbol : '';
  const kind = kinds.find((k) => k === pickedKind) ?? '';
  const picked = symbol !== '' || kind !== '';
  const found = rows.filter(
    (t) => (symbol === '' || t.symbol === symbol) && (kind === '' || t.kind === kind),
  );
  const pick = (nextSymbol: string, nextKind: LedgerKind | '') => {
    setSymbol(nextSymbol);
    setKind(nextKind);
    setTurned([]);
  };
  const lines = (some: readonly LedgerTransaction[]) =>
    some.map((t) => (
      <tr key={t.id}>
        <td>
          {formatDay(t.day)}{' '}
          {t.warning !== null && (
            <Badge tone="warning" title={datesIn(t.warning)}>
              Closed
            </Badge>
          )}{' '}
          {t.as_imported !== null && (
            <Badge title="Changed since its file was imported; Undo import deletes it too">
              Edited
            </Badge>
          )}
        </td>
        <td>{accountOf(t.account_id)}</td>
        <td>{KIND_LABELS[t.kind]}</td>
        <td>{t.symbol ?? ''}</td>
        <td className={styles.num}>
          {t.kind === 'split'
            ? `×${format(t.ratio, 'ratio')}`
            : t.units === null
              ? ''
              : format(t.units, 'quantity')}
        </td>
        <td className={styles.num}>{t.price === null ? '' : unitPrice(t.price, t.currency)}</td>
        <td className={styles.num}>
          {money(t.amount, t.currency)}
          {t.kind === 'fx' && t.to_currency !== null && ` → ${money(t.to_amount, t.to_currency)}`}
        </td>
        <td className={styles.num}>{t.fee === 0 ? '' : money(t.fee, t.currency)}</td>
        <td className={styles.num}>{t.tax === 0 ? '' : money(t.tax, t.currency)}</td>
        <td dir="auto">{amountsIn(t.note)}</td>
        <td>
          <span className={styles.rowActions}>
            <IconButton
              label={`Edit the ${transactionName(t)}`}
              icon={<Pencil size={14} />}
              tooltipSide="left"
              onClick={() => {
                onEdit(t);
              }}
            />
            <IconButton
              label={`Delete the ${transactionName(t)}`}
              icon={<Trash2 size={14} />}
              tooltipSide="left"
              onClick={() => {
                onDelete(t);
              }}
            />
          </span>
        </td>
      </tr>
    ));
  const years = [...byYear(found, (t) => t.day)];
  return (
    <section className={styles.section} aria-label="Transactions">
      <div className={styles.headingRow}>
        <h2 className={styles.heading}>Transactions</h2>
        <div className={styles.headingTools}>
          {found.length > 0 && (
            <ExportButtons
              name="Transactions"
              file={['transactions', symbol, kind]}
              table={() => transactionsTable(found, accountOf)}
            />
          )}
        </div>
      </div>
      {rows.length > 1 && (
        <div className={styles.bar}>
          <label className={styles.field}>
            Symbol
            <select
              className={styles.small}
              value={symbol}
              onChange={(e) => {
                pick(e.target.value, kind);
              }}
            >
              <option value="">All symbols</option>
              {symbols.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label className={styles.field}>
            Kind
            <select
              className={styles.small}
              value={kind}
              onChange={(e) => {
                pick(symbol, e.target.value as LedgerKind | '');
              }}
            >
              <option value="">All kinds</option>
              {kinds.map((k) => (
                <option key={k} value={k}>
                  {KIND_LABELS[k]}
                </option>
              ))}
            </select>
          </label>
          {picked && (
            <>
              <Button
                onClick={() => {
                  pick('', '');
                }}
              >
                Show all
              </Button>
              <span className={styles.muted} role="status">
                {found.length === 0
                  ? 'No transaction is of both'
                  : `${format(found.length, 'count')} of ${plural(rows.length, 'transaction')}`}
              </span>
            </>
          )}
        </div>
      )}
      <table className={planner.table} aria-label="Transactions">
        <thead>
          <tr>
            <th scope="col">Date</th>
            {HEADERS.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
            {NUMBERS.map((h) => (
              <th key={h} scope="col" className={styles.num}>
                {h}
              </th>
            ))}
            <th scope="col">Note</th>
            <th scope="col">
              <span className="visually-hidden">Edit or delete</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.length < FOLD_FROM
            ? lines(found)
            : years.map(([year, within], i) => {
                const shown = (picked || i === 0) !== turned.includes(year);
                return (
                  <Fragment key={year}>
                    <YearRow
                      year={year}
                      shown={shown}
                      onToggle={() => {
                        setTurned(
                          turned.includes(year)
                            ? turned.filter((y) => y !== year)
                            : [...turned, year],
                        );
                      }}
                    >
                      <td colSpan={COLUMNS - 1}>{plural(within.length, 'transaction')}</td>
                    </YearRow>
                    {shown && lines(within)}
                  </Fragment>
                );
              })}
        </tbody>
      </table>
    </section>
  );
}
