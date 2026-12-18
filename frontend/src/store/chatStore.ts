import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

/**
 * The chat panel's own state (XY8, ADR 0180): the conversation open in it and whether "this
 * screen" goes with a question (on at first, the user's answer 5), both remembered between visits.
 */
interface ChatState {
  conversationId: number | null;
  screen: boolean;
  open: (id: number | null) => void;
  setScreen: (on: boolean) => void;
}

export const useChatStore = create<ChatState>()(
  persist(
    (set) => ({
      conversationId: null,
      screen: true,
      open: (conversationId) => {
        set({ conversationId });
      },
      setScreen: (screen) => {
        set({ screen });
      },
    }),
    {
      name: 'chartlab.chat',
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ conversationId: s.conversationId, screen: s.screen }),
      merge: (persisted, current) => {
        const p = isRecord(persisted) ? persisted : {};
        const id = p['conversationId'];
        return {
          ...current,
          conversationId: typeof id === 'number' && Number.isInteger(id) ? id : null,
          screen: typeof p['screen'] === 'boolean' ? p['screen'] : true,
        };
      },
    },
  ),
);
