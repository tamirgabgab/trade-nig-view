import { useState } from 'react';

import panel from './IndicatorSettingsPanel.module.css';

/** The compared index: a symbol, 1 to 20 characters, applied when the field is left. */
export function EquityIndexField({
  value,
  onCommit,
}: {
  value: string;
  onCommit: (v: string) => void;
}) {
  const [text, setText] = useState(value);
  const [shown, setShown] = useState(value);
  if (shown !== value) {
    setShown(value);
    setText(value);
  }
  return (
    <div className={panel.field}>
      <label htmlFor="settings-equity-index" className={panel.label}>
        Compared index
      </label>
      <input
        id="settings-equity-index"
        className={panel.control}
        value={text}
        maxLength={20}
        onChange={(event) => {
          setText(event.target.value.toUpperCase());
        }}
        onBlur={() => {
          const v = text.trim();
          if (v === '') setText(value);
          else onCommit(v);
        }}
      />
    </div>
  );
}
