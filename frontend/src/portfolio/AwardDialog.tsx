import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { useAddAwards, useSaveAward, type LedgerAward, type LedgerAwardIn } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import confirm from '../components/ConfirmDialog.module.css';
import { DateField } from '../components/DateField.tsx';
import panel from '../components/ForecastPanel.module.css';
import { localToday } from '../components/lessonsView.ts';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { awardName } from './ledgerView.ts';
import styles from './Portfolio.module.css';

type NumberField = 'units' | 'price' | 'sold' | 'vest_years' | 'cliff_months';

/** Adds an RSU grant or an ESPP purchase, or corrects one (RM10, ADR 0244). */
export function AwardDialog({
  award,
  onClose,
}: {
  award: LedgerAward | null;
  onClose: () => void;
}) {
  const rsu = useSettingsStore((s) => s.equity.rsu);
  const [kind, setKind] = useState<LedgerAwardIn['kind']>(award?.kind ?? 'rsu');
  const [symbol, setSymbol] = useState(award?.symbol ?? '');
  const [day, setDay] = useState(award?.day ?? '');
  const [every, setEvery] = useState(award?.vest_every ?? rsu.vest_every);
  const [counted, setCounted] = useState(false);
  const [typed, setTyped] = useState<Record<NumberField, string>>({
    units: award === null ? '' : String(award.units),
    price: award?.kind === 'espp' ? String(award.price) : '',
    sold: String(award?.sold ?? 0),
    vest_years: String(award?.vest_years ?? rsu.vest_years),
    cliff_months: String(award?.cliff_months ?? rsu.cliff_months),
  });
  const add = useAddAwards();
  const save = useSaveAward();
  const { error, isPending } = award === null ? add : save;
  const first = useRef<HTMLInputElement>(null);
  const number = (label: string, field: NumberField, limits: { min: number; max?: number }) => (
    <label className={styles.field}>
      {label}
      <input
        className={shell.input}
        type="number"
        step={field === 'vest_years' || field === 'cliff_months' ? 1 : 'any'}
        {...limits}
        required
        value={typed[field]}
        onChange={(e) => {
          setTyped({ ...typed, [field]: e.target.value });
        }}
      />
    </label>
  );
  return (
    <ModalShell
      title={award === null ? 'Add employer’s shares' : `Edit ${awardName(award)}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#shares-from-your-employer"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          const body: LedgerAwardIn = {
            kind,
            symbol: symbol.trim(),
            day,
            units: Number(typed.units),
            price: kind === 'espp' ? Number(typed.price) : 0,
            // A purchase has no vesting: a field that is not on screen is not sent as it was left.
            vest_years: kind === 'rsu' ? Number(typed.vest_years) : rsu.vest_years,
            cliff_months: kind === 'rsu' ? Number(typed.cliff_months) : rsu.cliff_months,
            vest_every: kind === 'rsu' ? every : rsu.vest_every,
            sold: Number(typed.sold),
          };
          const done = { onSuccess: onClose };
          if (award === null) add.mutate([body], done);
          else {
            if (counted) body.saved = localToday();
            save.mutate({ id: award.id, award: body }, done);
          }
        }}
      >
        <div className={styles.wide}>
          <SegmentedControl
            label="What it is"
            options={[
              { value: 'rsu', label: 'RSU grant' },
              { value: 'espp', label: 'ESPP purchase' },
            ]}
            value={kind}
            onChange={setKind}
          />
        </div>
        <label className={styles.field}>
          Symbol
          <input
            ref={first}
            className={shell.input}
            value={symbol}
            maxLength={20}
            required
            onChange={(e) => {
              setSymbol(e.target.value);
            }}
          />
        </label>
        <div className={styles.field}>
          <span>{kind === 'rsu' ? 'Granted on' : 'Bought on'}</span>
          <DateField
            label={kind === 'rsu' ? 'Granted on' : 'Bought on'}
            value={day}
            min="1990-01-01"
            max={localToday()}
            onChange={setDay}
          />
        </div>
        {number('Units', 'units', { min: 0 })}
        {number('Units sold so far', 'sold', { min: 0 })}
        {kind === 'espp' ? (
          number('Price paid for a unit', 'price', { min: 0 })
        ) : (
          <>
            {number('Vests over (years)', 'vest_years', { min: 1, max: 10 })}
            {number('First vest after (months)', 'cliff_months', { min: 0, max: 24 })}
            <label className={styles.field}>
              Then every
              <select
                className={shell.input}
                value={every}
                onChange={(e) => {
                  setEvery(Number(e.target.value) as typeof every);
                }}
              >
                <option value={1}>Month</option>
                <option value={3}>3 months</option>
                <option value={12}>Year</option>
              </select>
            </label>
          </>
        )}
        <p className={`${styles.note} ${styles.wide}`}>
          Units and prices as they count today, after any split. What was sold is the oldest units.
        </p>
        {award !== null && (
          <label className={`${panel.check} ${styles.wide}`}>
            <input
              type="checkbox"
              checked={counted}
              onChange={(e) => {
                setCounted(e.target.checked);
              }}
            />
            They count every split up to today (now: up to {formatDay(award.saved)})
          </label>
        )}
        {error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {errorText(error)}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={
              isPending ||
              symbol.trim() === '' ||
              day === '' ||
              !(Number(typed.units) > 0) ||
              (kind === 'espp' && !(Number(typed.price) > 0))
            }
          >
            Save shares
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
