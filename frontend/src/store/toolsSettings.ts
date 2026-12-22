import { isRecord } from '../api/client.ts';
import type { AppSettings } from '../api/settings.ts';
import {
  sanitizePersisted as sanitizeToolOptions,
  useDrawingStore,
  type Persisted,
} from './drawingStore.ts';
import { sanitizePicks, useIndicatorPicks, type Picks } from './indicatorPicksStore.ts';
import { newest, useLaneLooks, type LaneLooks } from './laneLooks.ts';

/**
 * Settings › Indicators & drawings' options (DEF10, ADR 0139): the indicators dialog's favourites
 * and recently added, and the drawing tools' magnet, Stay in drawing mode, last tools and icon;
 * and the looks of the Logic analyzer's lanes (LK9b). Their stores keep a local copy (the looks'
 * does not); the settings document in `app.db` is their home.
 */
export type ToolsDoc = AppSettings['tools'];

function toolsOf(picks: Picks, options: Persisted, lanes: LaneLooks): ToolsDoc {
  return {
    favourites: picks.favourites,
    recent: picks.recent,
    recent_symbols: picks.recentSymbols,
    recent_symbols_kept: picks.recentSymbolsKept,
    magnet: options.magnet,
    stay_in_drawing: options.stayInDrawing,
    last_tool: options.lastTool,
    last_style: options.lastStyle,
    icon: options.iconName,
    lanes,
  };
}

/** The app's own: nothing picked, the options off. */
export const appTools = (): ToolsDoc =>
  toolsOf(sanitizePicks(undefined), sanitizeToolOptions(undefined), {});

/** The options the stores hold now. */
export const toolsNow = (): ToolsDoc =>
  toolsOf(useIndicatorPicks.getState(), useDrawingStore.getState(), useLaneLooks.getState().looks);

/** Put the document's options in the stores, each checked by its store's sanitizer. */
export function setTools(t: Partial<ToolsDoc> | undefined): void {
  const doc = t ?? {};
  useIndicatorPicks.setState(
    sanitizePicks({
      ...doc,
      recentSymbols: doc.recent_symbols,
      recentSymbolsKept: doc.recent_symbols_kept,
    }),
  );
  useDrawingStore.setState(
    sanitizeToolOptions({
      lastTool: doc.last_tool,
      lastStyle: doc.last_style,
      magnet: doc.magnet,
      stayInDrawing: doc.stay_in_drawing,
      iconName: doc.icon,
    }),
  );
  useLaneLooks.setState({ looks: newest(doc.lanes ?? {}) }); // two windows' may be too many
}

/** Call `listener` when an option changes (not on every drawing edit or hover). */
export function subscribeTools(listener: () => void): () => void {
  const stops = [
    useIndicatorPicks.subscribe(listener),
    useLaneLooks.subscribe(listener),
    useDrawingStore.subscribe((s, p) => {
      if (
        s.magnet !== p.magnet ||
        s.stayInDrawing !== p.stayInDrawing ||
        s.lastTool !== p.lastTool ||
        s.lastStyle !== p.lastStyle ||
        s.iconName !== p.iconName
      ) {
        listener();
      }
    }),
  ];
  return () => {
    for (const stop of stops) stop();
  };
}

/** A key this browser kept before DEF10 (its state), read once: the key is removed. */
function takeOld(key: string): unknown {
  try {
    const raw = localStorage.getItem(key);
    if (raw === null) return undefined;
    localStorage.removeItem(key);
    const parsed: unknown = JSON.parse(raw);
    return isRecord(parsed) ? parsed['state'] : undefined;
  } catch {
    return undefined; // no storage, or not JSON
  }
}

/** The picks and options this browser kept before DEF10 go in once, over the server's (a change
 *  to save); called once the document is read, so nothing is lost while the backend is down. */
export function moveOldTools(): void {
  const picks = takeOld('chartlab.indicatorPicks');
  if (picks !== undefined) useIndicatorPicks.setState(sanitizePicks(picks));
  const options = takeOld('chartlab.drawingTools');
  if (options !== undefined) useDrawingStore.setState(sanitizeToolOptions(options));
}
