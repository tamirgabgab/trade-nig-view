import type { ChatMessage } from '../api/chat.ts';
import { datesIn } from '../components/calendar.ts';
import { amountsIn } from '../components/formatNumber.ts';
import { ChatMarkdown } from './ChatMarkdown.tsx';
import styles from './ChatPanel.module.css';
import { costText } from './chatCost.ts';
import { ProposalCard } from './ProposalCard.tsx';
import { ToolCallRow } from './ToolCallRow.tsx';

/**
 * One message: the user's question, or Claude's answer (its text, its tool rows, its proposals'
 * cards, its cost). Each
 * is laid out by its own direction (the user's answer 1): Hebrew right to left.
 */
export function ChatMessageView({ message, live }: { message: ChatMessage; live: boolean }) {
  if (message.role === 'user') {
    return (
      <div className={styles.question} dir="auto">
        {amountsIn(message.text ?? '')}
        {message.screen && <span className={styles.muted}> · with this screen</span>}
      </div>
    );
  }
  const parts = message.parts ?? [];
  return (
    <div className={styles.answer}>
      {parts.map((p, i) =>
        p.kind === 'tool' ? (
          <ToolCallRow key={p.id ?? i} part={p} />
        ) : p.kind === 'proposal' && p.proposal ? (
          <ProposalCard key={p.proposal.id} proposal={p.proposal} />
        ) : (
          <div key={i} dir="auto" className={styles.text}>
            <ChatMarkdown text={p.text ?? ''} />
          </div>
        ),
      )}
      {live && parts.length === 0 && (
        <p className={styles.muted} role="status">
          Thinking…
        </p>
      )}
      {message.error !== null && message.error !== undefined && (
        <p className={styles.error} role="alert">
          {datesIn(message.error)}
        </p>
      )}
      {message.stopped && <p className={styles.muted}>Stopped.</p>}
      {message.usage !== null && message.usage !== undefined && (
        <p className={styles.cost}>{costText(message.usage)}</p>
      )}
    </div>
  );
}
