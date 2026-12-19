import { Trash2 } from 'lucide-react';
import { useRef, useState } from 'react';

import {
  useDeleteBasket,
  useSaveBasket,
  type LedgerAccount,
  type LedgerBasket,
} from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { format } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import styles from './Portfolio.module.css';

/** The funds' average management fees a year, as the Planner's (2024): a new basket's start. */
const FEES: Partial<Record<LedgerAccount['kind'], string>> = {
  study_fund: '0.55',
  provident_fund: '0.64',
  investment_provident_fund: '0.64',
};

interface Row {
  symbol: string;
  weight: string;
}

const typed = (text: string) => (text.trim() === '' ? 0 : Number(text));

/**
 * What a fund's (or a Model portfolio's) value follows between its balances (XY13): securities
 * with weights in percent and the cash, adding up to 100; the management fee a year and of each
 * deposit; and the hedged share of a foreign security's currency.
 */
export function BasketDialog({
  account,
  basket,
  onClose,
}: {
  account: LedgerAccount;
  basket: LedgerBasket | undefined;
  onClose: () => void;
}) {
  const [rows, setRows] = useState<Row[]>(
    basket?.members.map((m) => ({ symbol: m.symbol, weight: String(m.weight) })) ?? [
      { symbol: '', weight: '100' },
    ],
  );
  const [cash, setCash] = useState(String(basket?.cash ?? 0));
  const [feeBalance, setFeeBalance] = useState(
    String(basket?.fee_balance ?? FEES[account.kind] ?? 0),
  );
  const [feeDeposit, setFeeDeposit] = useState(String(basket?.fee_deposit ?? 0));
  const [hedged, setHedged] = useState(String(basket?.hedged ?? 0));
  const save = useSaveBasket();
  const remove = useDeleteBasket();
  const first = useRef<HTMLInputElement>(null);
  const total = rows.reduce((sum, r) => sum + typed(r.weight), 0) + typed(cash);
  const set = (k: number, patch: Partial<Row>) => {
    setRows(rows.map((r, i) => (i === k ? { ...r, ...patch } : r)));
  };
  const number = (label: string, value: string, onChange: (v: string) => void, max: number) => (
    <label className={styles.field}>
      {label}
      <input
        className={shell.input}
        type="number"
        min={0}
        max={max}
        step="any"
        value={value}
        onChange={(e) => {
          onChange(e.target.value);
        }}
      />
    </label>
  );
  const error = save.error ?? remove.error;

  return (
    <ModalShell
      title={`Basket of ${account.name}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#a-basket-for-a-fund"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(
            {
              account: account.id,
              basket: {
                members: rows
                  .filter((r) => r.symbol.trim() !== '')
                  .map((r) => ({ symbol: r.symbol.trim(), weight: typed(r.weight) })),
                cash: typed(cash),
                fee_balance: typed(feeBalance),
                fee_deposit: typed(feeDeposit),
                hedged: typed(hedged),
              },
            },
            { onSuccess: onClose },
          );
        }}
      >
        <p className={`${styles.note} ${styles.wide}`}>
          Between two balances the value moves each day by the securities&apos; returns at these
          weights (rebalanced daily, dividends reinvested); each new balance replaces the estimate.
        </p>
        {rows.map((r, k) => (
          <div key={k} className={`${styles.member} ${styles.wide}`}>
            <label className={styles.field}>
              Security {k + 1}
              <input
                ref={k === 0 ? first : undefined}
                className={shell.input}
                value={r.symbol}
                placeholder="SPY"
                onChange={(e) => {
                  set(k, { symbol: e.target.value });
                }}
              />
            </label>
            <label className={styles.field}>
              Weight of security {k + 1} (%)
              <input
                className={shell.input}
                type="number"
                min={0}
                max={100}
                step="any"
                value={r.weight}
                onChange={(e) => {
                  set(k, { weight: e.target.value });
                }}
              />
            </label>
            <IconButton
              label={`Remove security ${String(k + 1)}`}
              disabled={rows.length === 1}
              onClick={() => {
                setRows(rows.filter((_, i) => i !== k));
              }}
              icon={<Trash2 size={16} />}
            />
          </div>
        ))}
        <div className={styles.wide}>
          <Button
            size="sm"
            disabled={rows.length >= 20}
            onClick={() => {
              setRows([...rows, { symbol: '', weight: '0' }]);
            }}
          >
            Add security
          </Button>
        </div>
        {number('Cash (%)', cash, setCash, 100)}
        {number('Management fee a year (%)', feeBalance, setFeeBalance, 5)}
        {number('Fee of each deposit (%)', feeDeposit, setFeeDeposit, 10)}
        {number('Foreign currency hedged (%)', hedged, setHedged, 100)}
        <p className={`${styles.note} ${styles.wide}`} aria-live="polite">
          Total {format(total, 'percent')}
          {Math.abs(total - 100) > 0.01 && ': the weights and the cash must add up to 100%'}
        </p>
        {error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {error.message}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          {basket !== undefined && (
            <Button
              variant="danger"
              onClick={() => {
                remove.mutate(account.id, { onSuccess: onClose });
              }}
            >
              Remove basket
            </Button>
          )}
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={save.isPending || Math.abs(total - 100) > 0.01}
          >
            Save basket
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
