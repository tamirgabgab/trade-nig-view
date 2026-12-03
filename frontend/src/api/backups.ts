import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';

/**
 * The backups of `app.db` and `bars.db` (M0, ADR 0091), `/api/backups`: the backend makes them
 * (daily, weekly); Settings → Data shows them and backs up now. A restore is a script, with the
 * backend stopped.
 */

export type Backups = Schemas['BackupsOut'];

const KEY = ['backups'];

function parse(body: unknown): Backups {
  if (!isRecord(body) || !Array.isArray(body['backups'])) {
    throw new Error('Unexpected backups response');
  }
  return body as Backups;
}

export const useBackups = () =>
  useQuery({ queryKey: KEY, queryFn: ({ signal }) => apiGet('/backups', parse, { signal }) });

/** Back `app.db` up now; the answer (a failure in its `warning`) replaces the list. */
export function useBackUpNow(): () => Promise<Backups> {
  const client = useQueryClient();
  return () =>
    apiPost('/backups', {}, parse).then((backups) => {
      client.setQueryData(KEY, backups);
      return backups;
    });
}

/** The backend's warning (a failed backup, or none in two days) as a toast when the app opens. */
export function useBackupWarning(): void {
  const warning = useBackups().data?.warning ?? null;
  const shown = useRef(false);
  useEffect(() => {
    if (warning === null || shown.current) return;
    shown.current = true;
    useUiStore.getState().showToast(`${warning}. See Settings › Data.`);
  }, [warning]);
}
