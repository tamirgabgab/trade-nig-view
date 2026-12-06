import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useEarnings, useEarningsActions, type EarningsWhen } from '../api/earnings.ts';
import { Button } from './Button.tsx';
import { DateField } from './DateField.tsx';
import styles from './ForecastPanel.module.css';

const WHEN: readonly (readonly [EarningsWhen, string])[] = [
  ['unknown', 'Time unknown'],
  ['before_open', 'Before the open'],
  ['after_close', 'After the close'],
];

/**
 * A stock's next earnings date, entered by hand (DT8, ADR 0128: ChartLab has no source for it),
 * and when in the day. The Trade plan warns when a planned trade holds it.
 */
export function EarningsDateForm({ symbol }: { symbol: string }) {
  const stored = useEarnings(symbol).data?.report ?? null;
  const { save, clear } = useEarningsActions(symbol);
  const [draft, setDraft] = useState<{ symbol: string; date: string; when: EarningsWhen } | null>(
    null,
  );
  const shown =
    draft?.symbol === symbol
      ? draft
      : { symbol, date: stored?.date ?? '', when: stored?.when ?? 'unknown' };
  const failed = save.error ?? clear.error;
  return (
    <form
      className={styles.settings}
      aria-label="Next earnings"
      onSubmit={(event) => {
        event.preventDefault();
        if (shown.date === '') return;
        // The draft stays until the date is read back, so the old one does not flash.
        save.mutate(
          { date: shown.date, when: shown.when },
          {
            onSettled: () => {
              setDraft(null);
            },
          },
        );
      }}
    >
      <DateField
        label="Next earnings"
        value={shown.date}
        optional
        onChange={(date) => {
          setDraft({ ...shown, date });
        }}
      />
      <label className={styles.field}>
        When
        <select
          value={shown.when}
          onChange={(event) => {
            setDraft({ ...shown, when: event.target.value as EarningsWhen });
          }}
        >
          {WHEN.map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      </label>
      <Button type="submit" disabled={shown.date === '' || save.isPending}>
        Save date
      </Button>
      {stored !== null && (
        <Button
          type="button"
          disabled={clear.isPending}
          onClick={() => {
            clear.mutate(undefined, {
              onSettled: () => {
                setDraft(null);
              },
            });
          }}
        >
          Clear date
        </Button>
      )}
      {failed !== null && (
        <p className={styles.empty} role="alert">
          Not saved: {errorText(failed)}
        </p>
      )}
    </form>
  );
}
