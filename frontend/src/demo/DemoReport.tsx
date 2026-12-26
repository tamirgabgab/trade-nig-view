import { Copy } from 'lucide-react';
import { useState } from 'react';

import type { DemoDay, DemoStep } from '../api/demo.ts';
import { Button } from '../components/Button.tsx';
import { copyText } from '../components/copyText.ts';
import { formatBarTime } from '../components/formatClock.ts';
import { amountsIn } from '../components/formatNumber.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import styles from './Demo.module.css';
import { reportText, type Marks } from './demoView.ts';

/** The report before it is copied (the user's answer): what is shown is what goes out. */
export function DemoReport({
  steps,
  marks,
  day,
}: {
  steps: readonly DemoStep[];
  marks: Marks;
  day: DemoDay | undefined;
}) {
  const [notes, setNotes] = useState(true);
  const zone = useDisplayTimeZone();
  const text = amountsIn(
    reportText(steps, marks, day, notes, (at) => formatBarTime(Math.floor(at / 60) * 60, zone)),
  );
  return (
    <div className={styles.report}>
      <label className={styles.check}>
        <input
          type="checkbox"
          checked={notes}
          onChange={(event) => {
            setNotes(event.target.checked);
          }}
        />
        Include my notes
      </label>
      <p className={styles.hint}>
        Read it before you paste it: your notes go out as you wrote them. The rest holds step
        numbers, results and the demo day&apos;s reasons, with no amount, holding or key of yours.
      </p>
      <pre className={styles.preview} dir="auto" tabIndex={0} aria-label="The report">
        {text}
      </pre>
      <Button
        variant="primary"
        onClick={() => {
          void copyText(text, 'the demo report');
        }}
      >
        <Copy size={14} aria-hidden="true" /> Copy the report
      </Button>
    </div>
  );
}
