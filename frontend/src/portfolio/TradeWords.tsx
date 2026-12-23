import type { LedgerBroken, LedgerTheses } from '../api/ledger.ts';
import shell from '../components/ModalShell.module.css';
import { localToday } from '../components/lessonsView.ts';
import styles from './Portfolio.module.css';
import { RulesBroken } from './RulesBroken.tsx';
import { ThesisFields, type ThesisText } from './ThesisFields.tsx';

/** What the user says of a trade as they type it; all of it can be left out. */
export interface Words {
  /** Its review is '' until a line of it is typed: the day offered then. */
  thesis: ThesisText;
  reason: string;
  as_written: boolean | null;
}

/**
 * Beside a buy or a sale in the transaction form (RM9, ADR 0242): a thesis offered for a symbol
 * with none, the rules the trade breaks with a line for why, and for a sale whether it is for the
 * reason the thesis has. Nothing here stops the trade from being saved.
 */
export function TradeWords({
  symbol,
  offer,
  sellWhen,
  broken,
  words,
  onChange,
}: {
  symbol: string;
  /** The theses, for a buy of a symbol with none; undefined: no offer. */
  offer: LedgerTheses | undefined;
  /** What the thesis of what is sold says; undefined: nothing to ask. */
  sellWhen: string | undefined;
  broken: readonly LedgerBroken[];
  words: Words;
  onChange: (words: Words) => void;
}) {
  return (
    <>
      {offer !== undefined && (
        <details className={styles.wide}>
          <summary>Write why you buy {symbol} (you can skip it)</summary>
          <div className={styles.form}>
            <ThesisFields
              value={{ ...words.thesis, review: words.thesis.review || offer.next_review }}
              onChange={(thesis) => {
                onChange({ ...words, thesis });
              }}
              today={localToday()}
            />
          </div>
        </details>
      )}
      {sellWhen !== undefined && (
        <div className={styles.wide}>
          <p className={styles.note} dir="auto">
            You wrote that this would make you sell {symbol}: {sellWhen}
          </p>
          <label className={styles.field}>
            Is this the reason?
            <select
              className={`${shell.input} ${styles.small}`}
              value={words.as_written === null ? '' : String(words.as_written)}
              onChange={(e) => {
                const v = e.target.value;
                onChange({ ...words, as_written: v === '' ? null : v === 'true' });
              }}
            >
              <option value="">Skip</option>
              <option value="true">Yes</option>
              <option value="false">No</option>
            </select>
          </label>
        </div>
      )}
      {broken.length > 0 && (
        <div className={styles.wide}>
          <RulesBroken broken={broken} />
          <label className={styles.field}>
            Why, in a line (you can save without it)
            <input
              className={shell.input}
              dir="auto"
              maxLength={300}
              value={words.reason}
              onChange={(e) => {
                onChange({ ...words, reason: e.target.value });
              }}
            />
          </label>
        </div>
      )}
    </>
  );
}
