import { useState } from 'react';

import type { Block } from '../api/schematic.ts';
import styles from './BlockEditor.module.css';

/** A parameter of a block (LK13): a list where its values are known, else a field that is set on
 *  leaving it or with Enter. One left out shows its default. What is typed while an earlier value
 *  is on its way or drawn stays, and so does a refused one, until the block has another value. */
export function BlockParam({
  pin,
  label,
  settled,
  onSet,
}: {
  pin: Block['pins'][number];
  label: string;
  /** The drawing is of the last change: none is on its way. */
  settled: boolean;
  /** Whether the value was taken. */
  onSet: (text: string) => Promise<boolean>;
}) {
  const value = pin.text ?? '';
  const [shown, setShown] = useState(value);
  /** What the field has in place of the drawing's value. */
  const [typed, setTyped] = useState<string | null>(null);
  /** The value that was set last, until it is drawn or refused. */
  const [sent, setSent] = useState<string | null>(null);
  if (value !== shown) {
    setShown(value);
    if (sent === null) setTyped(null);
  }
  if (settled && sent !== null) {
    setSent(null);
    if (typed === sent) setTyped(null);
  }
  const set = (text: string) => {
    const next = text.trim();
    if (next === '' || next === (sent ?? value)) {
      setTyped(sent);
      return;
    }
    setTyped(next);
    setSent(next);
    void onSet(next).then((made) => {
      if (!made) setSent((last) => (last === next ? null : last));
    });
  };
  if (pin.options.length > 0)
    return (
      <select
        aria-label={label}
        value={sent ?? value}
        onChange={(e) => {
          set(e.target.value);
        }}
      >
        {!pin.options.includes(value) && <option value={value}>{value}</option>}
        {pin.options.map((o) => (
          <option key={o} value={o}>
            {o.replaceAll('"', '')}
          </option>
        ))}
      </select>
    );
  return (
    <input
      className={styles.param}
      aria-label={label}
      value={typed ?? value}
      maxLength={64}
      spellCheck={false}
      autoComplete="off"
      onChange={(e) => {
        setTyped(e.target.value);
      }}
      onBlur={() => {
        set(typed ?? value);
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter') {
          e.preventDefault(); // not the dialog underneath's submit
          set(typed ?? value);
        }
      }}
    />
  );
}
