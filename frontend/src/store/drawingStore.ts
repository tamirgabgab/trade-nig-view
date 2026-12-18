import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { ICON_NAMES, type IconName } from '../drawings/iconPaths.ts';
import type { MagnetMode } from '../drawings/snap.ts';
import { lookOf } from '../drawings/manager.ts';
import { POINT_COUNT, type Drawing, type DrawingType } from '../drawings/types.ts';
import { sanitizeDrawings, type DrawingDefault } from './myDefaultsStore.ts';

/**
 * Drawings of the charted symbol plus the drawing tool state. The drawings come from and go to
 * the backend (useDrawingsSync); the tool options (magnet, stay in drawing mode, last tool of
 * each toolbar group, the icon) are Settings › Indicators & drawings (DEF10), kept here as a local
 * copy.
 */
export interface DrawingState {
  /** Symbol the drawings belong to (null until loaded) and the revision they were read at. */
  symbol: string | null;
  revision: number;
  drawings: Drawing[];
  /** Bumped by every user change, so the sync knows what to save. */
  edits: number;

  /** Tool being drawn with, or null for the cursor. */
  tool: DrawingType | null;
  /** The icon the Icon tool places (the last one picked in the Icons flyout). */
  iconName: IconName;
  setIconName: (name: IconName) => void;
  /** A toolbar tool that is not a drawing: the eraser (stays on) or Zoom in (one box). */
  pointerTool: 'eraser' | 'zoom' | null;
  setPointerTool: (tool: 'eraser' | 'zoom' | null) => void;
  /** Last tool picked in each toolbar group (the group button repeats it). */
  lastTool: Record<string, DrawingType>;
  /** The look last set by hand on each tool's drawings: a new one starts with it (SA1). */
  lastStyle: Partial<Record<DrawingType, DrawingDefault>>;
  magnet: MagnetMode;
  stayInDrawing: boolean;
  lockAll: boolean;
  hideAll: boolean;
  selectedId: string | null;
  hoverId: string | null;

  load: (symbol: string, revision: number, drawings: Drawing[]) => void;
  saved: (revision: number) => void;
  setTool: (tool: DrawingType | null, group?: string) => void;
  setMagnet: (mode: MagnetMode) => void;
  toggle: (flag: 'stayInDrawing' | 'lockAll' | 'hideAll') => void;
  select: (id: string | null) => void;
  hover: (id: string | null) => void;
  add: (drawing: Drawing) => void;
  update: (id: string, change: (drawing: Drawing) => Drawing) => void;
  /** `update` for a change of look made by hand: its tool remembers the drawing's new look. */
  editLook: (id: string, change: (drawing: Drawing) => Drawing) => void;
  /** Forget the look remembered for `type` (the next drawing: my default, or the app's). */
  forgetLook: (type: DrawingType) => void;
  /** Remove one drawing; returns it, its position and symbol, so `restore` can undo it. */
  remove: (id: string) => Removed | null;
  /** Put a removed drawing back (only on the symbol it came from). */
  restore: (removed: Removed) => void;
  /** Replace the loaded drawings (undo/redo); the selection goes if its drawing does. */
  replaceAll: (drawings: Drawing[]) => void;
  /** Remove every drawing of the symbol; returns them so `restoreAll` can undo it. */
  removeAll: () => RemovedAll;
  /** Put the drawings back (only on the symbol they came from), before any drawn since. */
  restoreAll: (removed: RemovedAll) => void;
  /** Forget the loaded drawings (a symbol switch, until the new ones arrive). */
  unload: () => void;
}

export interface RemovedAll {
  drawings: Drawing[];
  symbol: string | null;
}

export interface Removed {
  drawing: Drawing;
  index: number;
  symbol: string | null;
}

export type Persisted = Pick<
  DrawingState,
  'lastTool' | 'lastStyle' | 'magnet' | 'stayInDrawing' | 'iconName'
>;

const MAGNETS: readonly MagnetMode[] = ['off', 'weak', 'strong'];

const isTool = (v: unknown): v is DrawingType =>
  typeof v === 'string' && Object.hasOwn(POINT_COUNT, v);

/** Only well-formed preferences survive from storage. */
export function sanitizePersisted(persisted: unknown): Persisted {
  const r = isRecord(persisted) ? persisted : {};
  const last = isRecord(r['lastTool']) ? r['lastTool'] : {};
  return {
    lastTool: Object.fromEntries(
      // Only a tool that still exists: the settings document refuses any other (DEF10).
      Object.entries(last).filter((e): e is [string, DrawingType] => isTool(e[1])),
    ),
    lastStyle: sanitizeDrawings(r['lastStyle']),
    magnet: MAGNETS.find((m) => m === r['magnet']) ?? 'off',
    stayInDrawing: r['stayInDrawing'] === true,
    iconName: ICON_NAMES.find((n) => n === r['iconName']) ?? 'arrow-up',
  };
}

const now = () => new Date().toISOString();

export const useDrawingStore = create<DrawingState>()(
  persist(
    (set, get) => ({
      symbol: null,
      revision: 0,
      drawings: [],
      edits: 0,
      tool: null,
      pointerTool: null,
      iconName: 'arrow-up',
      setIconName: (iconName) => {
        set({ iconName });
      },
      lastTool: {},
      lastStyle: {},
      magnet: 'off',
      stayInDrawing: false,
      lockAll: false,
      hideAll: false,
      selectedId: null,
      hoverId: null,

      load: (symbol, revision, drawings) => {
        set({ symbol, revision, drawings, edits: 0, selectedId: null, hoverId: null });
      },
      saved: (revision) => {
        set({ revision });
      },
      unload: () => {
        set({ symbol: null, revision: 0, drawings: [], edits: 0, selectedId: null, hoverId: null });
      },
      setPointerTool: (pointerTool) => {
        set({ pointerTool, tool: null, hoverId: null });
      },
      setTool: (tool, group) => {
        set((s) => ({
          tool,
          pointerTool: tool === null ? s.pointerTool : null,
          selectedId: tool === null ? s.selectedId : null,
          lastTool:
            tool !== null && group !== undefined ? { ...s.lastTool, [group]: tool } : s.lastTool,
        }));
      },
      setMagnet: (magnet) => {
        set({ magnet });
      },
      toggle: (flag) => {
        set((s) => ({
          [flag]: !s[flag],
          // Nothing stays selected (toolbar, Del) behind "hide all".
          ...(flag === 'hideAll' && !s.hideAll ? { selectedId: null, hoverId: null } : {}),
        }));
      },
      select: (selectedId) => {
        set({ selectedId });
      },
      hover: (hoverId) => {
        if (get().hoverId !== hoverId) set({ hoverId });
      },
      add: (drawing) => {
        const stamp = now();
        set((s) => ({
          drawings: [...s.drawings, { ...drawing, created_at: stamp, updated_at: stamp }],
          edits: s.edits + 1,
        }));
      },
      update: (id, change) => {
        set((s) => ({
          drawings: s.drawings.map((d) => (d.id === id ? { ...change(d), updated_at: now() } : d)),
          edits: s.edits + 1,
        }));
      },
      editLook: (id, change) => {
        get().update(id, change);
        const drawing = get().drawings.find((d) => d.id === id);
        if (drawing === undefined) return;
        set((s) => ({ lastStyle: { ...s.lastStyle, [drawing.type]: lookOf(drawing) } }));
      },
      forgetLook: (type) => {
        set((s) => ({
          lastStyle: Object.fromEntries(Object.entries(s.lastStyle).filter(([t]) => t !== type)),
        }));
      },
      remove: (id) => {
        const drawings = get().drawings;
        const index = drawings.findIndex((d) => d.id === id);
        const drawing = drawings[index];
        if (drawing === undefined) return null;
        set((s) => ({
          drawings: drawings.filter((d) => d.id !== id),
          edits: s.edits + 1,
          selectedId: s.selectedId === id ? null : s.selectedId,
          hoverId: s.hoverId === id ? null : s.hoverId,
        }));
        return { drawing, index, symbol: get().symbol };
      },
      restore: ({ drawing, index, symbol }) => {
        set((s) => {
          if (s.symbol !== symbol || s.drawings.some((d) => d.id === drawing.id)) return s;
          const drawings = [...s.drawings];
          drawings.splice(index, 0, drawing);
          return { drawings, edits: s.edits + 1 };
        });
      },
      replaceAll: (drawings) => {
        set((s) => ({
          drawings,
          edits: s.edits + 1,
          selectedId: drawings.some((d) => d.id === s.selectedId) ? s.selectedId : null,
          hoverId: null,
        }));
      },
      removeAll: () => {
        const { drawings, symbol } = get();
        set((s) => ({ drawings: [], edits: s.edits + 1, selectedId: null, hoverId: null }));
        return { drawings, symbol };
      },
      restoreAll: ({ drawings, symbol }) => {
        set((s) => {
          if (s.symbol !== symbol) return s;
          const ids = new Set(s.drawings.map((d) => d.id));
          const back = drawings.filter((d) => !ids.has(d.id));
          return { drawings: [...back, ...s.drawings], edits: s.edits + 1 };
        });
      },
    }),
    {
      // A new key (DEF10): `chartlab.drawingTools`, the copy kept before, moves into the document
      // once (`moveOldTools`).
      name: 'chartlab.tools.drawing',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s): Persisted => ({
        lastTool: s.lastTool,
        lastStyle: s.lastStyle,
        magnet: s.magnet,
        stayInDrawing: s.stayInDrawing,
        iconName: s.iconName,
      }),
      migrate: (persisted) => sanitizePersisted(persisted),
      merge: (persisted, current) => ({ ...current, ...sanitizePersisted(persisted) }),
    },
  ),
);
