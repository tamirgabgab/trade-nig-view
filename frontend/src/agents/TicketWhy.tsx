import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import type { Board, Ticket } from '../api/agents.ts';
import { useAssistantInfo } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { explainTicket, useSavedWhy } from '../api/claudeReviews.ts';
import { useBoardCalibration } from '../api/evaluation.ts';
import { formatDay } from '../components/calendar.ts';
import { usageText } from '../components/claudeUsage.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { filledText } from './ticketText.ts';
import { ClaudeMeter } from '../components/ClaudeMeter.tsx';
import { ClaudeOff } from '../components/ClaudeOff.tsx';
import { Button } from '../components/Button.tsx';

/**
 * A ticket's Why (AG7, ADR 0098): Claude's words on the card's own facts, every number filled
 * from the card. Made on Explain and kept: Explain again with the same numbers costs nothing, with
 * other numbers it is made again. Claude sees no symbol, date, holdout or filter line, and changes
 * nothing.
 */
export function TicketWhy({ ticket, board }: { ticket: Ticket; board: Board }) {
  const model = board.model ?? '';
  const info = useAssistantInfo();
  const saved = useSavedWhy(board.profile, model, ticket);
  const calibration = useBoardCalibration(board.profile, board.model ?? null);
  const client = useQueryClient();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const why = saved.data ?? null;

  const explain = () => {
    setPending(true);
    setError(null);
    explainTicket(board.profile, model, ticket, calibration.data ?? null)
      .then(
        (out) => {
          client.setQueryData(
            ['why', board.profile, model, ticket.symbol, ticket.time, ticket.action],
            out,
          );
        },
        (e: unknown) => {
          setError(errorText(e));
        },
      )
      .finally(() => {
        setPending(false);
      });
  };

  return (
    <section aria-labelledby="ticket-why" className={styles.why}>
      <h3 id="ticket-why">Why</h3>
      {why !== null && (
        <>
          <p>{filledText(why.text, why.facts)}</p>
          <p className={styles.muted}>
            Claude, from this card as of {formatDay(why.made_at.slice(0, 10))} ·{' '}
            {usageText(
              why.usage,
              info.data?.models.find((m) => m.id === why.usage.model)?.label ?? why.usage.model,
            )}
          </p>
        </>
      )}
      {info.data?.enabled === false ? (
        why === null && <ClaudeOff to="explain a recommendation" />
      ) : (
        <p>
          <Button
            disabled={
              pending ||
              model === '' ||
              saved.isPending ||
              calibration.isPending ||
              info.data === undefined
            }
            onClick={explain}
          >
            Explain
          </Button>{' '}
          <span className={styles.muted} role={pending ? 'status' : undefined}>
            {pending
              ? 'Claude is explaining…'
              : why === null
                ? 'Claude explains this card from its own numbers (no symbol, date or holdout).'
                : 'Again: kept as it is while the card’s numbers are the same, made again if they changed.'}
          </span>
        </p>
      )}
      {info.data?.enabled === true && <ClaudeMeter pending={pending} />}
      {error !== null && (
        <p className={research.error} role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
