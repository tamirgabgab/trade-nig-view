import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { oneOf } from '../components/formatNumber.ts';
import { MOVER_LISTS, type MoverList } from '../markets/moverRows.ts';
import { useUiStore } from './uiStore.ts';

/** The ranges of GET /api/wall, all of daily bars. */
export const WALL_RANGES = ['1M', '3M', '6M', '1Y', '5Y'] as const;
export type WallRange = (typeof WALL_RANGES)[number];
export const WALL_SIZES = ['small', 'medium', 'large'] as const;
export type WallSize = (typeof WALL_SIZES)[number];
export const WALL_SORTS = ['list', 'day', 'range', 'name'] as const;
export type WallSort = (typeof WALL_SORTS)[number];

/** The list on the wall (WV4). A watchlist is by name, an account's holdings (XY16) too. */
export type WallSource =
  | { kind: 'watchlist'; name: string }
  /** Every real account's holdings. */
  | { kind: 'holdings' }
  /** The Screener page's result. */
  | { kind: 'screener' }
  | { kind: 'movers'; market: string; list: MoverList; period: string }
  /** Symbols handed over by a list: the rows picked in it, a Model portfolio's holdings. */
  | { kind: 'symbols'; name: string; symbols: readonly string[] };

export interface WallState {
  /** Null: never opened from a list, so the active watchlist. */
  source: WallSource | null;
  range: WallRange;
  size: WallSize;
  sort: WallSort;
  /** Every chart in percent on one scale; off: each fills its card. */
  sameScale: boolean;
}

const words = (v: unknown): string[] =>
  Array.isArray(v) ? v.filter((x) => typeof x === 'string') : [];

function sanitizeSource(raw: unknown): WallSource | null {
  if (!isRecord(raw)) return null;
  const text = (key: string) => (typeof raw[key] === 'string' ? raw[key] : '');
  switch (raw['kind']) {
    case 'watchlist':
      return { kind: 'watchlist', name: text('name') };
    case 'holdings':
    case 'screener':
      return { kind: raw['kind'] };
    case 'movers':
      return {
        kind: 'movers',
        market: text('market'),
        list: oneOf(MOVER_LISTS, raw['list'], 'up'),
        period: text('period'),
      };
    case 'symbols':
      return { kind: 'symbols', name: text('name'), symbols: words(raw['symbols']) };
    default:
      return null;
  }
}

/** The wall of charts as it was left, kept in this browser: a way of looking, not a setting. */
export const useWallStore = create<WallState>()(
  persist(
    (): WallState => ({
      source: null,
      range: '6M',
      size: 'medium',
      sort: 'list',
      sameScale: false,
    }),
    {
      name: 'chartlab.wall',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      merge: (persisted, current) => {
        const p = isRecord(persisted) ? persisted : {};
        return {
          source: sanitizeSource(p['source']),
          range: oneOf(WALL_RANGES, p['range'], current.range),
          size: oneOf(WALL_SIZES, p['size'], current.size),
          sort: oneOf(WALL_SORTS, p['sort'], current.sort),
          sameScale: p['sameScale'] === true,
        };
      },
    },
  ),
);

/** Open the wall on a list. */
export function openWall(source: WallSource): void {
  useWallStore.setState({ source });
  useUiStore.getState().setView('wall');
}
