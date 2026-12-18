import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import type { ChatProposal } from '../api/chat.ts';
import { useIndicatorList } from '../api/indicators.ts';
import { Button } from '../components/Button.tsx';
import { format } from '../components/formatNumber.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './ChatPanel.module.css';
import { markCard, useLiveChat } from './liveChat.ts';
import { applyProposal, blocked, proposalTitle } from './proposals.ts';

const STATE_TEXT = { applied: 'Applied.', dismissed: 'Dismissed.' } as const;

/**
 * A proposal of Claude's in the conversation (XY10, the user's answers 5 and 8): what Apply
 * changes, Claude's reason, the numbers it rests on each with its tool (or "not from a tool"),
 * Apply and Dismiss. A refused one is grey with its reason. A drawing for a symbol not on the
 * chart offers Open <symbol> first (answer 4); a page offers Open (not an undo step).
 */
export function ProposalCard({ proposal: p }: { proposal: ChatProposal }) {
  const client = useQueryClient();
  // The conversation shown (its card's state is kept there), and whether an answer streams (its
  // save at the end would overwrite a state kept meanwhile).
  const conversation = useLiveChat((s) => s.loaded);
  const busy = useLiveChat((s) => s.streaming);
  const indicators = useIndicatorList().data;
  // What `blocked` reads, so the card follows the chart.
  useDrawingStore((s) => s.symbol);
  useIndicatorStore((s) => s.instances.length);
  const [working, setWorking] = useState(false);
  const title = proposalTitle(p, indicators);
  const why = p.state === 'proposed' ? blocked(p) : null;
  const symbol = p.kind === 'drawing' ? (p.symbol ?? null) : null;
  const off = busy || working || conversation === null;

  const apply = () => {
    if (conversation === null) return;
    setWorking(true);
    const hooks = {
      undone: () => {
        markCard(conversation, p.id, 'proposed');
      },
      redone: () => {
        markCard(conversation, p.id, 'applied');
      },
    };
    void applyProposal(p, client, hooks)
      .then((done) => {
        if (done) markCard(conversation, p.id, 'applied');
      })
      .finally(() => {
        setWorking(false);
      });
  };

  return (
    <section
      className={styles.card}
      data-state={p.state}
      aria-label={`Claude's proposal: ${title}`}
    >
      <div className={styles.cardTitle}>{title}</div>
      {p.reason !== '' && <div dir="auto">{p.reason}</div>}
      {(p.basis ?? []).length > 0 && (
        <ul className={styles.basis}>
          {(p.basis ?? []).map((b, i) => (
            <li key={i}>
              {b.label}: {format(b.value, 'number')}
              <span className={styles.muted}>
                {b.tool === null ? ' · not from a tool' : ` · from ${b.tool}`}
              </span>
            </li>
          ))}
        </ul>
      )}
      {p.state === 'refused' && <p className={styles.toolError}>Refused: {p.error}</p>}
      {(p.state === 'applied' || p.state === 'dismissed') && (
        <p className={styles.muted}>{STATE_TEXT[p.state]}</p>
      )}
      {p.state === 'proposed' && (
        <div className={styles.cardActions}>
          {symbol !== null && why === `Open ${symbol} first` ? (
            <Button
              size="sm"
              variant="primary"
              onClick={() => {
                useUiStore.getState().setView('chart');
                useChartStore.getState().setSymbol(symbol);
              }}
            >
              Open {symbol}
            </Button>
          ) : (
            <Button
              size="sm"
              variant="primary"
              disabled={off || why !== null}
              title={why ?? undefined}
              onClick={apply}
            >
              {p.kind === 'page' ? 'Open' : 'Apply'}
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            disabled={off}
            onClick={() => {
              if (conversation !== null) markCard(conversation, p.id, 'dismissed');
            }}
          >
            Dismiss
          </Button>
          {why !== null && why !== `Open ${symbol ?? ''} first` && (
            <span className={styles.muted}>{why}</span>
          )}
        </div>
      )}
    </section>
  );
}
