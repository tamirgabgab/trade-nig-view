import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { PROFILE_IDS, type ProfileId } from '../api/strategies.ts';
import { START_PROFILE, storedStartProfile } from './calcSettings.ts';

interface ProfileState {
  profile: ProfileId;
  setProfile: (profile: ProfileId) => void;
  /** The Leaderboard shows the trend portfolio's board, not the profile's (BT2). */
  portfolio: boolean;
  showPortfolio: () => void;
}

/**
 * The trader profile the user looks at (UX3): the Leaderboard, Recommendations, Reviews and
 * Accounts share it, and a pick in the Strategy tab sets it too. Remembered between visits. A
 * pick here never changes the Strategy tab's profile, which would close its strategy. The
 * Leaderboard's fifth choice, Portfolio, is not a profile: it is not remembered.
 */
export const useProfileStore = create<ProfileState>()(
  persist(
    (set) => ({
      profile: START_PROFILE,
      setProfile: (profile) => {
        set({ profile, portfolio: false });
      },
      portfolio: false,
      showPortfolio: () => {
        set({ portfolio: true });
      },
    }),
    {
      name: 'chartlab.profile',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({ profile: state.profile }),
      merge: (persisted, current) => {
        // Settings › Backtests' start-up profile (DEF6); Last: the one looked at last.
        const start = storedStartProfile();
        if (start !== 'last') return { ...current, profile: start };
        const value = isRecord(persisted) ? persisted['profile'] : undefined;
        return { ...current, profile: PROFILE_IDS.find((p) => p === value) ?? current.profile };
      },
    },
  ),
);
