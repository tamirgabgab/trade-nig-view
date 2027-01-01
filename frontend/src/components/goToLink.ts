import type { InboxLink } from '../api/inbox.ts';
import { SIDEBAR_TABS, VIEW_ORDER, useUiStore } from '../store/uiStore.ts';
import { openSide } from './openSide.ts';
import { chartHere, showOnChart } from './showOnChart.ts';

/** Go where a message happened: its symbol's chart (and a side panel tab), a view (and its tab), a
 *  Settings section. */
export function goToLink(link: InboxLink): void {
  const ui = useUiStore.getState();
  if (link.symbol) {
    // With a view after it, the place is this window's.
    if (link.view) chartHere(link.symbol);
    else {
      const tab = SIDEBAR_TABS.find((t) => t === link.tab);
      showOnChart(link.symbol, tab === undefined ? {} : { tab });
      return;
    }
  }
  const view = VIEW_ORDER.find((v) => v === link.view);
  if (view && link.tab) {
    ui.openPage(view, link.tab);
    return;
  }
  if (view) ui.setView(view);
  const tab = SIDEBAR_TABS.find((t) => t === link.tab);
  if (tab) openSide(tab);
  if (link.settings) ui.openSettingsSection(link.settings);
}
