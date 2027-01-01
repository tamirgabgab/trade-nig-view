import { notifyManager, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { useHealth } from '../api/health.ts';
import { formatBarTime } from '../components/formatClock.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { useNow } from '../components/useNow.ts';
import { keepAnswers, KEPT_MS, onScreen, putBack, useKeeping } from './kept.ts';
import styles from './Phone.module.css';
import { ReadAhead } from './ReadAhead.tsx';

/**
 * The phone without its computer (PH4, ADR 0323), in place of the computer's "does not answer"
 * card: what was kept is put back, under a line with the time of the oldest answer on the screen,
 * so no number is shown without its time. When the computer answers again all of it is asked again.
 */
export function Away() {
  const { down } = useHealth();
  const client = useQueryClient();
  const zone = useDisplayTimeZone();
  const [screen, setScreen] = useState(() => onScreen(client));
  const now = useNow(down ? 60_000 : null).getTime();
  const on = useKeeping((s) => s.on);
  useEffect(() => (on ? keepAnswers(client) : undefined), [client, on]);
  useEffect(() => {
    if (!down) return;
    const look = notifyManager.batchCalls(() => {
      setScreen((was) => {
        const is = onScreen(client);
        return is.at === was.at && is.missing === was.missing ? was : is;
      });
    });
    const stop = client.getQueryCache().subscribe(look);
    look();
    putBack(client).catch(() => undefined); // no store in this browser: the line alone
    return () => {
      stop();
      void client.invalidateQueries();
    };
  }, [down, client]);
  // An app left open for seven days without the computer shows no more than one opened then.
  useEffect(() => {
    if (!down) return;
    void client.resetQueries({
      predicate: ({ state }) => state.dataUpdatedAt > 0 && now - state.dataUpdatedAt >= KEPT_MS,
    });
  }, [down, client, now]);
  if (!down) return <ReadAhead />;
  return (
    <p className={styles.away} role="status">
      <strong>No answer from the computer.</strong>{' '}
      {screen.at !== null && (
        <>As of {formatBarTime(Math.floor(screen.at / 1000), zone, false, false)}. </>
      )}
      {screen.missing && 'What is missing here was not kept.'}
    </p>
  );
}
