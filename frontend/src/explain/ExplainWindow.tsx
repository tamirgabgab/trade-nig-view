import { ArrowLeft, Copy, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import { useExplanation, type Address, type Fact } from '../api/explain.ts';
import { LEDGER_KEY } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { copyText } from '../components/copyText.ts';
import { floatAt } from '../components/floatAt.ts';
import { amountsHidden } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { usePopoverDismiss } from '../components/usePopoverDismiss.ts';
import { Failed } from '../portfolio/Failed.tsx';
import { closeExplain, type Shown } from '../store/explainStore.ts';
import styles from './Explain.module.css';
import { copyOf, factText, howText, OPERATORS, rowsOf } from './explainView.ts';
import { FactRow } from './FactRow.tsx';
import { FactWhere } from './FactWhere.tsx';

const WIDTH = 380;
const isFact = (at: Address | Fact): at is Fact => 'label' in at;

/**
 * Where a number comes from (WV8, ADR 0273), beside it: what makes it, a step at a time down to
 * its sources, with Back. Esc or a click outside closes it.
 */
export function ExplainWindow({ of, value, opener: from }: Omit<Shown, 'id'>) {
  const [path, setPath] = useState<readonly (Address | Fact)[]>([of]);
  const [all, setAll] = useState(false);
  const at = path.at(-1) ?? of;
  const asked = useExplanation(isFact(at) ? null : at);
  const fact = isFact(at) ? at : asked.data;

  // The page's number was read earlier: when the ledger's moved since, the page reads it again.
  const client = useQueryClient();
  const now = path.length === 1 && !isFact(of) ? asked.data?.value : undefined;
  const moved =
    now !== undefined && value !== undefined && Math.abs(now - value) > 1e-9 * Math.abs(now) + 1e-6;
  useEffect(() => {
    if (!moved) return;
    for (const key of [
      'overview',
      'holdings',
      'if-sold',
      'performance',
      'income',
      'tax-year',
      'year-end',
    ]) {
      void client.invalidateQueries({ queryKey: [...LEDGER_KEY, key] });
    }
  }, [moved, client]);

  // Before the window takes the focus: what had it gets it back when nothing else took it.
  useEffect(() => {
    const before = document.activeElement;
    return () => {
      if (document.activeElement === document.body && before instanceof HTMLElement) before.focus();
    };
  }, []);
  const box = useRef<HTMLDivElement>(null);
  const opener = useRef(from);
  usePopoverDismiss(true, box, opener, closeExplain);
  const [place] = useState(() => {
    const spot = from.getBoundingClientRect();
    const width = Math.min(WIDTH, window.innerWidth - 16);
    const [over, under] = [spot.top, window.innerHeight - spot.bottom];
    // Under the number, or over it when that has more room; never on it.
    const below = under > Math.min(over, 320);
    const beside = { top: spot.top, bottom: spot.bottom, right: spot.left + width };
    const room = (below ? under : over) - 16;
    return { ...floatAt(beside, width, below ? 0 : Infinity), width, maxHeight: room };
  });

  const go = (next: readonly (Address | Fact)[]) => {
    setPath(next);
    setAll(false);
    box.current?.focus();
  };
  const hidden = amountsHidden();
  const { rows, rest } = fact === undefined ? { rows: [], rest: null } : rowsOf(fact, all);
  const how = fact === undefined ? null : howText(fact);
  return (
    <div
      ref={box}
      role="dialog"
      aria-label={
        fact === undefined ? 'Where this number comes from' : `Where ${fact.label} comes from`
      }
      tabIndex={-1}
      className={styles.window}
      style={place}
    >
      <div className={styles.head}>
        {path.length > 1 && (
          <IconButton
            label="Back"
            icon={<ArrowLeft size={16} />}
            tooltipSide="bottom"
            onClick={() => {
              go(path.slice(0, -1));
            }}
          />
        )}
        <h2 className={styles.title}>{fact?.label ?? 'Where it comes from'}</h2>
        <IconButton
          label="Close"
          icon={<X size={16} />}
          tooltipSide="bottom-end"
          onClick={closeExplain}
        />
      </div>
      <Failed error={asked.error} />
      {fact === undefined && asked.error === null && <Skeleton label="Taking it apart…" />}
      {fact !== undefined && (
        <>
          <p className={styles.result} data-result="">
            {factText(fact)}
          </p>
          <FactWhere fact={fact} />
          {how !== null && <p className={styles.how}>= {how}</p>}
          {rows.length > 0 && (
            <ul className={styles.rows}>
              {[...rows, ...(rest === null ? [] : [rest])].map((part, i) => (
                <FactRow
                  key={i}
                  fact={part}
                  operator={i > 0 && fact.how ? OPERATORS[fact.how] : undefined}
                  onOpen={(next) => {
                    go([...path, next]);
                  }}
                />
              ))}
            </ul>
          )}
          {rest !== null && (
            <Button
              onClick={() => {
                setAll(true);
              }}
            >
              Show all {fact.parts?.length}
            </Button>
          )}
          {(fact.notes ?? []).map((note) => (
            <p key={note} className={styles.note}>
              {note}
            </p>
          ))}
          <div className={styles.foot}>
            <p className={styles.note}>Computed at full precision; shown rounded.</p>
            <Button
              disabled={hidden}
              title={
                hidden
                  ? 'Your amounts are hidden (Alt+Shift+M)'
                  : 'This step at full precision, as a table to paste'
              }
              onClick={() => {
                void copyText(copyOf(fact), 'the explanation');
              }}
            >
              <Copy size={14} aria-hidden="true" /> Copy
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
