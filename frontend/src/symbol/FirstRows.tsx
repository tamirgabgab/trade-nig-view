import { useState, type ReactNode } from 'react';

import { Button } from '../components/Button.tsx';
import { format } from '../components/formatNumber.ts';
import today from '../today/Today.module.css';

/** The most rows of a part before Show all. */
const SHOWN = 5;

/** A part's first rows, and a button for the rest: `what` they are, "headlines". */
export function FirstRows({ rows, what }: { rows: readonly ReactNode[]; what: string }) {
  const [all, setAll] = useState(false);
  const count = format(rows.length, 'count');
  return (
    <>
      <ul className={today.rows}>{all ? rows : rows.slice(0, SHOWN)}</ul>
      {rows.length > SHOWN && (
        <Button
          variant="ghost"
          size="sm"
          aria-label={all ? `Show fewer ${what}` : `Show all ${count} ${what}`}
          onClick={() => {
            setAll(!all);
          }}
        >
          {all ? 'Show fewer' : `Show all ${count}`}
        </Button>
      )}
    </>
  );
}
