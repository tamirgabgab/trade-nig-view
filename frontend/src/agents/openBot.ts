import type { Bot } from '../api/accounts.ts';
import { PROFILE_IDS } from '../api/strategies.ts';
import { showBoard } from '../components/showBoard.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** To where a bot's next step is done. */
export function openBot(bot: Bot) {
  const ui = useUiStore.getState();
  if (bot.kind === 'account') ui.openRow({ place: 'account', id: bot.id, row: null });
  else if (bot.kind === 'proposal') ui.openPage('agents', 'research');
  else if (bot.kind === 'rule' && bot.board !== null) showBoard(bot.board);
  else {
    const profile = PROFILE_IDS.find((p) => p === bot.board);
    if (profile !== undefined) useProfileStore.getState().setProfile(profile);
    ui.openAgents({ tab: 'accounts', model: bot.id });
  }
}
