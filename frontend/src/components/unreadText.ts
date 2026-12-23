import { format } from './formatNumber.ts';

/** The unread count as the bell and the window's title write it (FL1, ADR 0245). */
export const unreadText = (unread: number): string =>
  unread > 99 ? '99+' : format(unread, 'count');
