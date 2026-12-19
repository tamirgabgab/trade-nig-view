import { useRef, useState } from 'react';

import { useSaveTerms, type LedgerAccount, type LedgerTerms } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import { sign } from './ledgerView.ts';
import styles from './Portfolio.module.css';

type Exempt = 'kind' | 'yes' | 'no';
/** The kinds exempt from capital-gains tax unless the flag says otherwise (the backend's). */
const EXEMPT_KINDS = new Set<LedgerAccount['kind']>([
  'study_fund',
  'provident_fund',
  'investment_provident_fund',
  'pension',
]);

/**
 * An account's trading fee and tax exemption (XY14, ADR 0194): the fee is the larger of a minimum
 * (in the account's currency) and a percent of the trade; the exemption is by the account's kind
 * unless set here (a self-managed IRA held as a brokerage, say).
 */
export function TermsDialog({
  account,
  terms,
  onClose,
}: {
  account: LedgerAccount;
  terms: LedgerTerms | undefined;
  onClose: () => void;
}) {
  const [feeMin, setFeeMin] = useState(String(terms?.fee_min ?? 0));
  const [feePct, setFeePct] = useState(String(terms?.fee_pct ?? 0));
  const flag = terms?.tax_exempt;
  const [exempt, setExempt] = useState<Exempt>(
    flag === undefined || flag === null ? 'kind' : flag ? 'yes' : 'no',
  );
  const save = useSaveTerms();
  const first = useRef<HTMLInputElement>(null);
  const min = Number(feeMin);
  const pct = Number(feePct);
  const ready = feeMin.trim() !== '' && feePct.trim() !== '' && min >= 0 && pct >= 0 && pct <= 100;
  const byKind = EXEMPT_KINDS.has(account.kind) ? 'exempt' : 'taxable';
  return (
    <ModalShell
      title={`Fees & tax: ${account.name}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#fees-and-tax"
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(
            {
              account: account.id,
              terms: {
                fee_min: min,
                fee_pct: pct,
                tax_exempt: exempt === 'kind' ? null : exempt === 'yes',
              },
            },
            { onSuccess: onClose },
          );
        }}
      >
        <label className={styles.field}>
          Smallest fee ({sign(account.currency)})
          <input
            ref={first}
            className={shell.input}
            inputMode="decimal"
            value={feeMin}
            onChange={(e) => {
              setFeeMin(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Fee (% of the trade)
          <input
            className={shell.input}
            inputMode="decimal"
            value={feePct}
            onChange={(e) => {
              setFeePct(e.target.value);
            }}
          />
        </label>
        <label className={`${styles.field} ${styles.wide}`}>
          Capital-gains tax
          <select
            className={shell.input}
            value={exempt}
            onChange={(e) => {
              setExempt(e.target.value as Exempt);
            }}
          >
            <option value="kind">By its kind ({byKind})</option>
            <option value="yes">Exempt</option>
            <option value="no">Taxable</option>
          </select>
        </label>
        <p className={`${styles.note} ${styles.wide}`}>
          A planned trade pays the larger of the smallest fee and the percent. An exempt account
          sells first in a plan and is out of the tax by year.
        </p>
        {save.error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {save.error.message}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={!ready || save.isPending}>
            Save fees &amp; tax
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
