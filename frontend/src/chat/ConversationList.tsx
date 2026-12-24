import { useQueryClient } from '@tanstack/react-query';
import { Pencil, Trash2 } from 'lucide-react';
import { useRef, useState } from 'react';

import {
  CONVERSATIONS_KEY,
  deleteConversation,
  renameConversation,
  restoreConversation,
  useConversations,
} from '../api/chat.ts';
import { errorText } from '../api/client.ts';
import { amountsIn } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { useChatStore } from '../store/chatStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './ChatPanel.module.css';
import { show, useLiveChat } from './liveChat.ts';

/** The kept conversations, the newest answer first: open, rename, delete (with Undo). */
export function ConversationList({ onPicked }: { onPicked: () => void }) {
  const client = useQueryClient();
  const rows = useConversations();
  const open = useChatStore((s) => s.conversationId);
  const streaming = useLiveChat((s) => s.streaming);
  const [editing, setEditing] = useState<number | null>(null);
  // The row being edited, read at once: the blur that follows Enter or Escape must not rename.
  const edited = useRef<number | null>(null);
  const edit = (id: number | null) => {
    edited.current = id;
    setEditing(id);
  };
  const [draft, setDraft] = useState('');
  const [error, setError] = useState<string | null>(null);
  const refresh = () => client.invalidateQueries({ queryKey: CONVERSATIONS_KEY });

  const rename = async (id: number) => {
    if (edited.current !== id) return;
    const title = draft.trim();
    edit(null);
    if (title === '') return;
    try {
      await renameConversation(id, title);
      await refresh();
    } catch (e) {
      setError(errorText(e));
    }
  };

  const remove = async (id: number, title: string) => {
    try {
      await deleteConversation(id);
      if (open === id) await show(null, client);
      await refresh();
      useUiStore.getState().showToast(`Deleted “${title}”`, () => {
        void restoreConversation(id).then(refresh);
      });
    } catch (e) {
      setError(errorText(e));
    }
  };

  if (rows.data === undefined) return null;
  return (
    <div className={styles.list} role="group" aria-label="Conversations">
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {rows.data.length === 0 && <p className={styles.muted}>No conversations yet.</p>}
      <ul>
        {rows.data.map((c) => (
          <li key={c.id} data-current={c.id === open ? '' : undefined}>
            {editing === c.id ? (
              <input
                aria-label={`New title of ${amountsIn(c.title)}`}
                value={draft}
                maxLength={80}
                autoFocus
                onChange={(e) => {
                  setDraft(e.target.value);
                }}
                onBlur={() => void rename(c.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') void rename(c.id);
                  if (e.key === 'Escape') {
                    e.preventDefault();
                    edit(null);
                  }
                }}
              />
            ) : (
              <button
                type="button"
                className={styles.listTitle}
                dir="auto"
                disabled={streaming}
                onClick={() => {
                  void show(c.id, client).then(onPicked);
                }}
              >
                {amountsIn(c.title)}
              </button>
            )}
            <IconButton
              label={`Rename ${amountsIn(c.title)}`}
              icon={<Pencil size={14} />}
              tooltipSide="left"
              onClick={() => {
                setDraft(c.title);
                edit(c.id);
              }}
            />
            <IconButton
              label={`Delete ${amountsIn(c.title)}`}
              icon={<Trash2 size={14} />}
              tooltipSide="left"
              disabled={streaming}
              onClick={() => void remove(c.id, c.title)}
            />
          </li>
        ))}
      </ul>
    </div>
  );
}
