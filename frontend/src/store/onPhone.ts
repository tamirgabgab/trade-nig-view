import type { View } from './uiStore.ts';

/**
 * Whether this is ChartLab on the phone (PH1, ADR 0320): the page that paired it says so in its own
 * browser's storage, which the computer's address never shares. Only what the app *does* there
 * follows from it (nothing is saved, no page that is not for it is asked for); what it *may* do is
 * the server's to refuse.
 */
export const onPhone = (): boolean => localStorage.getItem('chartlab.phone') === '1';

/** The views a phone may read (`app/phone/door.py`'s list). */
export const PHONE_VIEWS: ReadonlySet<View> = new Set<View>([
  'chart',
  'today',
  'portfolio',
  'calendar',
  'day',
  'markets',
  'symbol',
  'status',
  'alerts',
]);
