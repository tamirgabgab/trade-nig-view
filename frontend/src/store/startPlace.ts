import { startPlace } from './generalSettings.ts';
import { useSettingsStore } from './settingsStore.ts';
import { fromServerNow } from './settingsSync.ts';
import { useUiStore } from './uiStore.ts';

/**
 * Open on Settings › General's start view and tabs (DEF3) when the address names no place (an
 * address always wins). The settings may arrive from app.db a moment later (a cleared browser):
 * that first document applies too, unless the user went somewhere; the user's own edits in
 * Settings never move the app. Returns the stop.
 */
export function startAtStartPlace(): () => void {
  if (window.location.hash !== '') return () => undefined;
  let ours = false;
  const go = () => {
    ours = true;
    const ui = useUiStore.getState();
    useUiStore.setState(startPlace(useSettingsStore.getState().general, ui.last));
    ours = false;
  };
  go();
  const stopSettings = useSettingsStore.subscribe(() => {
    if (!fromServerNow()) return;
    stopSettings();
    go();
  });
  const stopUi = useUiStore.subscribe((s, prev) => {
    if (ours || (s.view === prev.view && s.pageTabs === prev.pageTabs)) return;
    stopSettings(); // the user went somewhere: their place, not the start's
    stopUi();
  });
  return () => {
    stopSettings();
    stopUi();
  };
}
