import { useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { ServerDownError } from '../api/client.ts';
import { useHealth } from '../api/health.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { saveNow } from '../store/layoutSync.ts';
import { onPhone } from '../store/onPhone.ts';
import { Button } from './Button.tsx';
import { EventTime } from './EventTime.tsx';
import styles from './ServerDown.module.css';

/** Over every view while ChartLab's server does not answer (QW2): what is on the screen stays and
 *  is said to be old, the queries wait (main.tsx), and it closes by itself when the server is
 *  back, asking again for what had already given up and saving a layout that could not be. */
export function ServerDown() {
  const { down, dataUpdatedAt, refetch } = useHealth();
  const client = useQueryClient();
  useEffect(() => {
    if (!down) return;
    return () => {
      void client.invalidateQueries({
        predicate: (q) => q.state.error instanceof ServerDownError,
      });
      if (useLayoutStore.getState().status === 'error') void saveNow();
    };
  }, [down, client]);
  if (!down) return null;
  return (
    <div className={styles.card} role="alert">
      <p>
        <strong>ChartLab&apos;s server does not answer.</strong>{' '}
        {dataUpdatedAt > 0 && (
          <>
            What is on the screen is from before{' '}
            <EventTime time={Math.floor(dataUpdatedAt / 1000)} />.{' '}
          </>
        )}
        {onPhone()
          ? 'The computer is off or asleep, or this phone is not connected to it: the screen fills in by itself.'
          : 'If ChartLab is closed, open it from its desktop icon: the screen fills in by itself.'}
      </p>
      <Button
        onClick={() => {
          void refetch();
        }}
      >
        Retry
      </Button>
    </div>
  );
}
