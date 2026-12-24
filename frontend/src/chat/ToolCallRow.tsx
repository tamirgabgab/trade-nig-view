import type { ChatPart } from '../api/chat.ts';
import styles from './ChatPanel.module.css';
import { datesIn } from '../components/calendar.ts';
import { amountsHidden } from '../components/formatNumber.ts';
import { toolLabel } from './toolLabel.ts';

/** Pretty JSON of a tool's answer when it is JSON, else the text as it came. */
function pretty(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

/**
 * A tool call in the conversation (the user's answer 7): one folded row, "read: AAPL 1D bars",
 * which opens to its input and its answer as JSON; a failed one is red with its error line.
 */
export function ToolCallRow({ part }: { part: ChatPart }) {
  const label = toolLabel(part.name ?? '', part.input);
  const state = part.ok === null || part.ok === undefined ? 'running' : part.ok ? 'ok' : 'failed';
  return (
    <details className={styles.tool} data-state={state}>
      <summary>
        {label}
        {state === 'running' && <span className={styles.muted}> …</span>}
        {state === 'failed' && (
          <span className={styles.toolError}> — {datesIn(part.result ?? '')}</span>
        )}
      </summary>
      {/* Raw numbers that do not say what they are: none while Hide amounts is on (QW5). */}
      {amountsHidden() ? (
        <p className={styles.muted}>Hidden while Hide amounts is on.</p>
      ) : (
        <>
          <p className={styles.muted}>Input</p>
          <pre dir="ltr">{JSON.stringify(part.input ?? {}, null, 2)}</pre>
          {part.result !== null && part.result !== undefined && (
            <>
              <p className={styles.muted}>Answer</p>
              <pre dir="ltr">{pretty(part.result)}</pre>
            </>
          )}
        </>
      )}
    </details>
  );
}
