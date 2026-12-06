import { useQuery } from '@tanstack/react-query';
import { unitsText } from './ticketText.ts';
import { useState } from 'react';

import type { Ticket } from '../api/agents.ts';
import { errorText } from '../api/client.ts';
import { postSize } from '../api/tradeSize.ts';
import { Button } from '../components/Button.tsx';
import { freshText, LIMITS } from '../components/sizingView.ts';
import { VerdictReasons } from '../components/VerdictReasons.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Agents.module.css';

/**
 * A ticket against my limits (DT4, DT5, ADR 0126), on request only: its size under Settings › Day
 * trading's limits (a model's ticket: no Kelly, no evidence ladder) and the pre-trade check. Read
 * only: the ticket's own size and numbers do not change.
 */
export function TicketCheck({ ticket: t }: { ticket: Ticket }) {
  const sizing = useSettingsStore((s) => s.sizing);
  const check = useSettingsStore((s) => s.check);
  const [asked, setAsked] = useState(false);
  const stop = t.exits?.stop ?? null;
  const target = t.exits?.target ?? null;
  const entry = t.order?.price ?? t.reference ?? t.close;
  const ready = stop !== null && target !== null;
  const sized = useQuery({
    queryKey: ['ticket-size', t.symbol, entry, stop, target, sizing, check],
    queryFn: () =>
      postSize({
        symbol: t.symbol,
        entry,
        stop: stop ?? entry,
        target: target ?? entry,
        immediate: t.order?.kind === 'market',
        model: true,
        sizing,
        check,
      }),
    enabled: asked && ready,
  });
  if (!['buy', 'sell_short', 'reverse'].includes(t.action)) return null;
  if (!ready) {
    return <p className={styles.muted}>Against my limits: no stop or target to size by.</p>;
  }
  if (!asked) {
    return (
      <Button
        size="sm"
        onClick={() => {
          setAsked(true);
        }}
      >
        Check against my limits
      </Button>
    );
  }
  const s = sized.data;
  return sized.isError ? (
    <p className={styles.muted} role="alert">
      No check: {errorText(sized.error)}
    </p>
  ) : s === undefined ? (
    <p className={styles.muted}>Sizing against your limits…</p>
  ) : (
    <div aria-label="Against my limits">
      <p>
        My limits: {unitsText(s.units)}
        {s.binding !== null && `, bound by ${LIMITS[s.binding].toLowerCase()}`}; last price{' '}
        {freshText(s.fresh)}.
      </p>
      <VerdictReasons verdict={s.check} />
    </div>
  );
}
