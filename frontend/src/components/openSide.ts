import { onPhone } from '../store/onPhone.ts';
import { useUiStore, type SidebarTab } from '../store/uiStore.ts';

/** A side panel tab lives on the chart: the chart first, then the tab. The phone's alerts are a page
 *  of their own (PH3), gone to at once, so Back returns to where the link was. */
export function openSide(tab: SidebarTab): void {
  const ui = useUiStore.getState();
  if (tab === 'alerts' && onPhone()) {
    ui.setView('alerts');
    return;
  }
  ui.setView('chart');
  ui.openSidebar(tab);
}
