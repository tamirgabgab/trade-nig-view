import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { onPhone } from '../store/onPhone.ts';
import { apiDelete, apiGet, apiPost, checked, type Schemas } from './client.ts';
import { settled } from './settled.ts';

/**
 * The notification centre (UT4, ADR 0189), `/api/inbox`: the backend's events (alerts and
 * watchers that fired, follow-ups, the paper accounts' notes, a failed backup) and the page's
 * kept toasts, newest first, with the unread count. Polled, so two windows agree.
 */
export type InboxMessage = Schemas['Message'];
export type InboxKind = InboxMessage['kind'];
export type InboxLink = Schemas['Link'];

const KEY = ['inbox'];
const POLL_MS = 10_000;
const none = () => undefined;

/** The newest messages, of every kind or of one. */
export const useInbox = (kind: InboxKind | 'all' = 'all') =>
  useQuery({
    queryKey: [...KEY, kind],
    queryFn: ({ signal }) =>
      apiGet(
        kind === 'all' ? '/inbox' : `/inbox?kind=${kind}`,
        (b) => checked(b, 'messages', 'inbox') as Schemas['InboxList'],
        { signal },
      ),
    refetchInterval: POLL_MS,
    // The title counts the unread while the window is hidden; a phone's battery matters more.
    refetchIntervalInBackground: !onPhone(),
    refetchOnWindowFocus: true,
  });

/** Mark messages read (null: every one), and clear the centre. */
export function useInboxActions() {
  const client = useQueryClient();
  const settle = settled(() => client.invalidateQueries({ queryKey: KEY }));
  const read = useMutation({
    mutationFn: (ids: number[] | null) => apiPost('/inbox/read', { ids }, none),
    onSettled: settle,
  });
  const clear = useMutation({
    mutationFn: () => apiDelete('/inbox'),
    onSettled: settle,
  });
  return { read: read.mutate, clear: clear.mutate };
}

/** Keep a toast (`uiStore.keepToasts`): best effort, a failure only loses the record. */
export function keepMessage(title: string, link: InboxLink | null): void {
  apiPost('/inbox', { title: title.slice(0, 500), link }, none).catch(none);
}
