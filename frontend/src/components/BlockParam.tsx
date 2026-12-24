import { useState } from 'react';

import type { Block } from '../api/schematic.ts';
import styles from './BlockEditor.module.css';

/** A parameter of a block (LK13): a list where its values are known, else a field that is set on
 *  leaving it or with Enter. One left out shows its default. What is typed while the drawing of the
 *  value before it is read stays. */
export function BlockParam({
  pin,
  label,
  onSet,
}: {
  pin: Block['pins'][number];
  label: string;
  onSet: (text: string) => void;
}) {
  const value = pin.text ?? '';
  const [typed, setTyped] = useState(value);
  const [shown, setShown] = useState(value);
  /** The value that was set, until the drawing has another (null: none is on its way). */
  const [sent, setSent] = useState<string | null>(null);
  if (value !== shown) {
    setShown(value);
    setSent(null);
    if (typed === (sent ?? shown)) setTyped(value);
  }
  const set = (text: string) => {
    const next = text.trim();
    if (next === '' || (next === value && sent === null)) {
      setTyped(sent ?? value);
      return;
    }
    setTyped(next);
    setSent(next);
    onSet(next);
  };
  if (pin.options.length > 0)
    return (
      <select
        aria-label={label}
        value={value}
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
      value={typed}
      maxLength={64}
      spellCheck={false}
      autoComplete="off"
      onChange={(e) => {
        setTyped(e.target.value);
      }}
      onBlur={() => {
        set(typed);
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter') {
          e.preventDefault(); // not the dialog underneath's submit
          set(typed);
        }
      }}
    />
  );
}
