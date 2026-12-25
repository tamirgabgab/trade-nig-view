import type { ProfileId } from '../api/strategies.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** To the Leaderboard, on `board`. */
export function showBoard(board: ProfileId | 'portfolio') {
  const { setProfile, showPortfolio } = useProfileStore.getState();
  if (board === 'portfolio') showPortfolio();
  else setProfile(board);
  useStrategyStore.getState().goTo('leaderboard');
  useUiStore.getState().openSidebar('strategy');
  useUiStore.getState().setView('chart');
}
