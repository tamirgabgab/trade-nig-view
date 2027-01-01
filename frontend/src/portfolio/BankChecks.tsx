import { useMarks, useSaveMark } from '../api/marks.ts';
import { Button } from '../components/Button.tsx';
import { useNow } from '../components/useNow.ts';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { BANK_CHECKS, bankCheckId } from './bankList.ts';
import { Failed } from './Failed.tsx';
import styles from './Portfolio.module.css';

/** In December, beside the year-end list: what to check with the bank before a sale, ticked and
 *  kept for `year` (DC1, ADR 0276). A tick changes no number. */
export function BankChecks({ year }: { year: number }) {
  const december = useNow(60_000).getMonth() === 11;
  const marks = useMarks();
  const { save, error } = useSaveMark();
  if (!december) return null;
  return (
    <fieldset className={styles.bankChecks}>
      <legend>Check with your bank before this year&apos;s last sales</legend>
      <Failed error={marks.error ?? error} />
      {BANK_CHECKS.map(([check, text]) => {
        const id = bankCheckId(year, check);
        return (
          <div key={check}>
            <label>
              <input
                type="checkbox"
                checked={marks.data?.has(id) ?? false}
                disabled={marks.data === undefined || onPhone()}
                onChange={(event) => {
                  save(id, { result: event.target.checked ? 'passed' : null });
                }}
              />
              {text}
            </label>
            {check === 'day' && (
              <Button
                data-edits=""
                onClick={() => {
                  useUiStore.getState().openSettingsSection('tax');
                }}
              >
                Set its answer
              </Button>
            )}
          </div>
        );
      })}
    </fieldset>
  );
}
