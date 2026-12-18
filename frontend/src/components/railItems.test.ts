import { movePinned, RAIL_ENTRIES, railOrder } from './railItems.ts';
import { RAIL_ITEMS } from '../store/generalSettings.ts';

describe('the rail’s buttons (UT2)', () => {
  it('has one entry for every button the settings know', () => {
    expect(RAIL_ENTRIES.map((e) => e.id).sort()).toEqual([...RAIL_ITEMS].sort());
  });

  it('orders the pinned by group, then as pinned', () => {
    expect(railOrder(['calendar', 'news', 'watchlist', 'stats']).map((e) => e.id)).toEqual([
      'watchlist',
      'news',
      'stats',
      'calendar',
    ]);
  });

  it('moves a button past the pinned neighbour of its own group only', () => {
    const pinned = ['watchlist', 'news', 'alerts', 'stats'] as const;
    expect(movePinned(pinned, 'stats', -1)).toEqual(['watchlist', 'stats', 'alerts', 'news']);
    expect(railOrder(movePinned(pinned, 'stats', -1)).map((e) => e.id)).toEqual([
      'watchlist',
      'alerts',
      'stats',
      'news',
    ]);
    // The first of its group stays; Alerts' only Market neighbour is Watchlist.
    expect(movePinned(pinned, 'watchlist', -1)).toEqual([...pinned]);
    expect(movePinned(pinned, 'alerts', -1)).toEqual(['alerts', 'news', 'watchlist', 'stats']);
  });
});
