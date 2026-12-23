import { useMutation } from '@tanstack/react-query';
import { unitsNumber } from '../agents/ticketText.ts';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { postCheckList, type ListRequest } from '../api/tradeSize.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import { datesIn } from './calendar.ts';
import styles from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { NumberField } from './NumberField.tsx';
import { ageText, LIMITS } from './sizingView.ts';
import { symbolName } from './symbolName.ts';

type Row = Required<ListRequest['rows'][number]> & { key: number };

const WHY = { capped: 'capped', dropped: 'dropped: under the minimum slice' } as const;

/**
 * Check a list (DT4, DT5, ADR 0126): a budget split over the rows by their weights (the cash
 * buffer off the top, each slice at most the position cap, a slice under the minimum dropped and
 * shared out), each row sized at its slice and its limits, then checked in order as if each one
 * that passed had filled. No History Run here: every row's evidence is thin.
 */
export function CheckListSection({
  symbol,
  entry,
  stop,
  target,
  accountId,
}: {
  symbol: string;
  entry: number;
  stop: number;
  target: number;
  accountId: string | null;
}) {
  const sizing = useSettingsStore((s) => s.sizing);
  const check = useSettingsStore((s) => s.check);
  const [rows, setRows] = useState<Row[]>([]);
  const [budget, setBudget] = useState<number | null>(null);
  const checked = useMutation({ mutationFn: postCheckList });
  const edit = (key: number, change: Partial<Row>) => {
    setRows((all) => all.map((r) => (r.key === key ? { ...r, ...change } : r)));
  };
  const shown = budget ?? sizing.account;
  const result = checked.data;
  return (
    <section className={styles.section} aria-label="Check a list">
      <h3 className={styles.heading}>Check a list</h3>
      <p className={styles.summary}>
        Split a budget over several plans by weight and check them in order, each passed one taken
        as filled. Add the drawing, then change each row’s symbol and prices.
      </p>
      {rows.map((r, i) => (
        <div
          key={r.key}
          className={styles.settings}
          role="group"
          aria-label={`Row ${String(i + 1)}`}
        >
          <label className={styles.field}>
            Symbol
            <input
              value={r.symbol}
              maxLength={20}
              onChange={(event) => {
                edit(r.key, { symbol: event.target.value.trim().toUpperCase() });
              }}
            />
          </label>
          {(['entry', 'stop', 'target'] as const).map((k) => (
            <NumberField
              key={k}
              label={`${k[0]?.toUpperCase() ?? ''}${k.slice(1)}`}
              kind="price"
              value={r[k]}
              above={0}
              max={1e15}
              step={0.01}
              onCommit={(v) => {
                edit(r.key, { [k]: v });
              }}
            />
          ))}
          <NumberField
            label="Weight"
            value={r.weight}
            min={0}
            max={1e6}
            step={1}
            onCommit={(v) => {
              edit(r.key, { weight: v });
            }}
          />
          <Button
            size="sm"
            variant="ghost"
            aria-label={`Remove row ${String(i + 1)}`}
            onClick={() => {
              setRows((all) => all.filter((x) => x.key !== r.key));
            }}
          >
            Remove
          </Button>
        </div>
      ))}
      <div className={styles.settings}>
        <NumberField
          label="Budget"
          kind="money"
          unit="$"
          value={shown}
          above={0}
          max={1e12}
          step={1000}
          onCommit={setBudget}
        />
        <Button
          size="sm"
          disabled={rows.length >= 50}
          onClick={() => {
            setRows((all) => [
              ...all,
              { key: (all.at(-1)?.key ?? 0) + 1, symbol, entry, stop, target, weight: 1 },
            ]);
          }}
        >
          Add the drawing
        </Button>
        <Button
          size="sm"
          variant="primary"
          disabled={rows.length === 0 || rows.some((r) => r.symbol === '') || checked.isPending}
          onClick={() => {
            checked.mutate({
              rows: rows.map((r) => ({
                symbol: r.symbol,
                entry: r.entry,
                stop: r.stop,
                target: r.target,
                weight: r.weight,
              })),
              budget: shown,
              account_id: accountId,
              sizing,
              check,
            });
          }}
        >
          Check the list
        </Button>
      </div>
      {checked.isError && (
        <p className={styles.empty} role="alert">
          No check: {errorText(checked.error)}
        </p>
      )}
      {result !== undefined && (
        <>
          <table className={styles.table} aria-label="Checked list">
            <thead>
              <tr>
                <th scope="col">Symbol</th>
                <th scope="col">Slice</th>
                <th scope="col">Units</th>
                <th scope="col">Bound by</th>
                <th scope="col">Last price</th>
                <th scope="col">Check</th>
              </tr>
            </thead>
            <tbody>
              {result.rows.map((r, i) => (
                // A row may repeat a symbol: its place is its key.
                <tr key={i}>
                  <th scope="row">
                    {symbolName(r.symbol)} {r.side === 'long' ? 'long' : 'short'}
                  </th>
                  <td>
                    {format(r.slice, 'money', { currency: '$' })}
                    {r.why !== null && ` (${WHY[r.why]})`}
                  </td>
                  <td>{unitsNumber(r.units)}</td>
                  <td>
                    {r.binding === null ? '—' : r.binding === 'slice' ? 'Slice' : LIMITS[r.binding]}
                  </td>
                  <td>{r.fresh.age_s === null ? 'None' : ageText(r.fresh.age_s)}</td>
                  <td>
                    <Badge tone={r.check.passed ? 'up' : 'down'}>
                      {r.check.passed ? 'PASS' : 'BLOCK'}
                    </Badge>{' '}
                    {r.check.reasons
                      .filter((x) => x.block)
                      .map((x) => datesIn(`${x.text} Fix: ${x.fix}`))
                      .join(' ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={styles.note}>
            Room after the {format(sizing.cash_buffer_pct, 'percent')} buffer:{' '}
            {format(result.room, 'money', { currency: '$' })}; unspent{' '}
            {format(result.unspent, 'money', { currency: '$' })}.
          </p>
        </>
      )}
    </section>
  );
}
