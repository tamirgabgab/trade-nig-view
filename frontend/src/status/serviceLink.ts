import type { ServiceRow } from '../api/status.ts';
import { openSide } from '../components/openSide.ts';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore, type SidebarTab, type View } from '../store/uiStore.ts';

const ui = () => useUiStore.getState();
const settings = (section: string) => () => {
  ui().openSettingsSection(section);
};
const side = (tab: SidebarTab) => () => {
  openSide(tab);
};
const page = (view: View, tab?: string) => () => {
  if (tab === undefined) ui().setView(view);
  else ui().openPage(view, tab);
};

const LINKS: Partial<Record<ServiceRow['id'], [string, () => void]>> = {
  history: ['Open Data quality', side('quality')],
  news: ['Open Settings › Market data', settings('market-data')],
  calendar: ['Open calendar', page('calendar')],
  halts: ['Open Settings › Market data', settings('market-data')],
  alerts: ['Open Alerts', side('alerts')],
  telegram: ['Open Settings › Notifications', settings('notifications')],
  accounts: ['Open Accounts', page('agents', 'accounts')],
  guard: ['Open Portfolio › Risk', page('portfolio', 'risk')],
  backups: ['Open Settings › Storage', settings('storage')],
  prices: ['Open Settings › Market data', settings('market-data')],
  board: ['Open watch board', page('board')],
};

/** The ones a phone has (PH2). */
const ON_PHONE: readonly ServiceRow['id'][] = ['calendar', 'alerts', 'guard'];

/** Where a service is seen or set: its button's words and what it does; null: nowhere of its own. */
export const serviceLink = (id: ServiceRow['id']) =>
  onPhone() && !ON_PHONE.includes(id) ? null : (LINKS[id] ?? null);
