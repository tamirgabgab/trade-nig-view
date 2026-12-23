import { DateField } from '../components/DateField.tsx';
import shell from '../components/ModalShell.module.css';
import styles from './Portfolio.module.css';

/** A thesis as typed. */
export interface ThesisText {
  why: string;
  sell_when: string;
  review: string;
}

/** A thesis' three lines (RM9): in its own dialog, and in the form of the buy it is written with. */
export function ThesisFields({
  value,
  onChange,
  today,
}: {
  value: ThesisText;
  onChange: (value: ThesisText) => void;
  today: string;
}) {
  const line = (key: 'why' | 'sell_when', label: string) => (
    <label className={`${styles.field} ${styles.wide}`}>
      {label}
      <input
        className={shell.input}
        dir="auto"
        maxLength={500}
        value={value[key]}
        onChange={(e) => {
          onChange({ ...value, [key]: e.target.value });
        }}
      />
    </label>
  );
  return (
    <>
      {line('why', 'Why I buy it')}
      {line('sell_when', 'What would make me sell')}
      <div className={styles.field}>
        <span aria-hidden="true">Look at it again on</span>
        <DateField
          label="Look at it again on"
          value={value.review}
          min={today}
          onChange={(review) => {
            onChange({ ...value, review });
          }}
        />
      </div>
    </>
  );
}
