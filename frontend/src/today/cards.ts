import { useSettingsStore } from '../store/settingsStore.ts';
import type { GeneralSettings, TodayCard } from '../store/generalSettings.ts';

/** Today's cards (DH6, ADR 0296), as the page and Customize name them. */
export const CARD_TITLES: Record<TodayCard, string> = {
  portfolio: 'Portfolio',
  upcoming: 'Coming up',
  goals: 'Goals',
  fired: 'What fired',
  accounts: 'Paper accounts',
  journal: 'Journal',
  calendar: 'Calendar',
  proposals: 'Proposals',
  problems: 'Data problems',
  movers: 'Movers',
};

/** The cards that open what a phone may not read (PH2): left out of Today there. */
const DESK_CARDS: readonly TodayCard[] = ['accounts', 'journal', 'proposals', 'problems'];

/** What is ahead: on the phone under what was (the user's choice, PH4). */
const AHEAD: readonly TodayCard[] = ['upcoming', 'goals', 'calendar'];

/** The phone's cards, in its own order: what was, then what is ahead. */
export const phoneCards = (order: readonly TodayCard[]): TodayCard[] =>
  order
    .filter((card) => !DESK_CARDS.includes(card))
    .sort((a, b) => Number(AHEAD.includes(a)) - Number(AHEAD.includes(b)));

/** Today's layout, and what changes it (kept in the settings, so in every window). */
export function useTodayLayout() {
  const layout = useSettingsStore((s) => s.general.today);
  const change = (patch: Partial<GeneralSettings['today']>) => {
    const { general, set } = useSettingsStore.getState();
    set({ general: { ...general, today: { ...general.today, ...patch } } });
  };
  return [layout, change] as const;
}
