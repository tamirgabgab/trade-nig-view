import type { InboxLink } from '../api/inbox.ts';
import { useChartStore } from '../store/chartStore.ts';
import { SIDEBAR_TABS, VIEW_ORDER, useUiStore } from '../store/uiStore.ts';

/** Go where a message happened: its symbol's chart (and a side panel tab), a view (and its tab), a
 *  Settings section. */
export function goToLink(link: InboxLink): void {
  const ui = useUiStore.getState();
  if (link.symbol) {
    useChartStore.getState().setSymbol(link.symbol);
    ui.setView('chart');
  }
  const view = VIEW_ORDER.find((v) => v === link.view);
  if (view && link.tab) {
    ui.openPage(view, link.tab);
    return;
  }
  if (view) ui.setView(view);
  const tab = SIDEBAR_TABS.find((t) => t === link.tab);
  if (tab) {
    ui.setView('chart');
    ui.openSidebar(tab);
  }
  if (link.settings) ui.openSettingsSection(link.settings);
}
