import { useState } from 'react';

import type { DemoDay, DemoStep } from '../api/demo.ts';
import type { Mark, MarkChange } from '../api/marks.ts';
import { ChatMarkdown } from '../chat/ChatMarkdown.tsx';
import { Badge, type BadgeTone } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { amountsIn } from '../components/formatNumber.ts';
import styles from './Demo.module.css';

const TONES: Record<DemoDay['lines'][number]['verdict'], BadgeTone> = {
  PASS: 'up',
  FAIL: 'down',
  SKIP: 'warning',
};

/** One step as the document has it (Hebrew, right to left), what the demo day said of it, and the
 *  user's own result and note. */
export function DemoStepRow({
  step,
  mark,
  verdict,
  onMark,
}: {
  step: DemoStep;
  mark: Mark | undefined;
  verdict: DemoDay['lines'][number] | undefined;
  /** None until the marks are read: a saved note must not be written over unseen. */
  onMark: ((change: MarkChange) => void) | undefined;
}) {
  const saved = mark?.note ?? '';
  const result = mark?.result ?? null;
  // What is typed until the field is left; null: the saved note, its amounts hidden like the rest.
  const [draft, setDraft] = useState<string | null>(null);
  const [asked, setAsked] = useState(false);
  const pick = (next: 'passed' | 'failed') => {
    onMark?.({ result: result === next ? null : next });
  };
  return (
    <li className={styles.step} data-result={result ?? undefined} aria-label={`Step ${step.id}`}>
      <div className={styles.head}>
        <strong>{step.number}</strong>
        <bdi className={styles.tag}>{step.tag}</bdi>
        {step.kind === 'setup' && <Badge>Prepares the next steps</Badge>}
        {step.due !== null && <Badge tone="warning">By {step.due}</Badge>}
      </div>
      <div className={styles.text} dir="rtl" lang="he">
        <ChatMarkdown text={step.text} />
      </div>
      {verdict !== undefined && (
        <p className={styles.verdict}>
          <Badge tone={TONES[verdict.verdict]}>{verdict.verdict}</Badge> {verdict.text}
        </p>
      )}
      <div className={styles.actions}>
        <Button
          size="sm"
          disabled={onMark === undefined}
          aria-pressed={result === 'passed'}
          onClick={() => {
            pick('passed');
          }}
        >
          Passed
        </Button>
        <Button
          size="sm"
          disabled={onMark === undefined}
          aria-pressed={result === 'failed'}
          onClick={() => {
            pick('failed');
          }}
        >
          Failed
        </Button>
        {saved === '' && !asked && (
          <Button
            size="sm"
            variant="ghost"
            disabled={onMark === undefined}
            onClick={() => {
              setAsked(true);
            }}
          >
            Add a note
          </Button>
        )}
      </div>
      {(saved !== '' || asked) && (
        <textarea
          className={styles.note}
          aria-label="Note"
          dir="auto"
          rows={2}
          maxLength={2000}
          autoFocus={asked}
          value={draft ?? amountsIn(saved)}
          onFocus={() => {
            setDraft(saved);
          }}
          onChange={(event) => {
            setDraft(event.target.value);
          }}
          onBlur={() => {
            const note = draft?.trim() ?? saved;
            if (note !== saved) onMark?.({ note });
            setDraft(null);
            setAsked(false);
          }}
        />
      )}
    </li>
  );
}
