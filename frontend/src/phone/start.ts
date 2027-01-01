import { onlineManager } from '@tanstack/react-query';

import { useSettingsStore } from '../store/settingsStore.ts';
import './phone.css';
import { startPhoneChart } from './phoneIndicators.ts';

const hideAmounts = () => {
  const { privacy, set } = useSettingsStore.getState();
  if (!privacy.hide_amounts) set({ privacy: { ...privacy, hide_amounts: true } });
};

/**
 * ChartLab on the phone, before its first render (PH2, ADR 0321): the phone's sizes; the manifest,
 * which makes it an app to install, and is not on the computer's page; Today, unless the address
 * names a place; and the amounts hidden at each opening, which is also each time the app is left:
 * coming back to it opens it, and the list of open apps shows its last picture.
 */
export function startPhone(): void {
  document.documentElement.dataset['phone'] = '';
  const manifest = document.createElement('link');
  manifest.rel = 'manifest';
  manifest.href = '/manifest.webmanifest';
  document.head.append(manifest);
  if (window.location.hash === '') window.history.replaceState(null, '', '/#/today');
  startPhoneChart();
  onlineManager.setEventListener(() => undefined); // the computer's silence says it (kept.ts)
  performance.setResourceTimingBufferSize(2000); // the files to keep are read from it (kept.ts)
  if ('serviceWorker' in navigator) void navigator.serviceWorker.register('/phone-sw.js');
  hideAmounts();
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') hideAmounts();
  });
}
