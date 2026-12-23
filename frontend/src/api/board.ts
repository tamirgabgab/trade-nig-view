import { useEffect, useState } from 'react';

import { apiGet, apiPut, isRecord, type Schemas } from './client.ts';

/**
 * The Watch board (NT6, ADR 0169): every active watcher × symbol as its last check left it, the
 * symbols' latest prices and Telegram's state. `GET /api/board/events` sends a `snapshot`, then
 * only what changed (`changes`, each with the next sequence number); the browser's reconnect
 * sends the last event's id, and the server goes on from there (or sends a snapshot again).
 */
export type WatchRow = Schemas['WatchRow'];
export type MachineStands = Schemas['MachineStands'];
export type BoardCondition = Schemas['BoardCondition'];
export type BoardPrice = Schemas['BoardPrice'];
export type TelegramState = Schemas['TelegramState'];
export type BoardSnapshot = Schemas['BoardSnapshot'];
export type BoardState = WatchRow['state'];

/** An event after the snapshot (the backend's `BoardChanges`, not in the OpenAPI document). */
export interface BoardChanges {
  seq: number;
  rows?: WatchRow[];
  removed?: string[];
  prices?: Record<string, BoardPrice>;
  telegram?: TelegramState | null;
}

export interface Board {
  seq: number;
  rows: Readonly<Record<string, WatchRow>>;
  prices: Readonly<Record<string, BoardPrice>>;
  telegram: TelegramState | null;
}

export const EMPTY_BOARD: Board = { seq: 0, rows: {}, prices: {}, telegram: null };

export function fromSnapshot(s: BoardSnapshot): Board {
  return {
    seq: s.seq,
    rows: Object.fromEntries(s.rows.map((r) => [r.key, r])),
    prices: s.prices,
    telegram: s.telegram,
  };
}

/** `board` with `changes` applied: rows replaced or removed, prices merged; an older event
 *  (its sequence number not past the board's) changes nothing. */
export function applyChanges(board: Board, changes: BoardChanges): Board {
  if (changes.seq <= board.seq) return board;
  const gone = new Set(changes.removed);
  const rows = Object.fromEntries(Object.entries(board.rows).filter(([key]) => !gone.has(key)));
  for (const row of changes.rows ?? []) rows[row.key] = row;
  return {
    seq: changes.seq,
    rows,
    prices: { ...board.prices, ...changes.prices },
    telegram: changes.telegram ?? board.telegram,
  };
}

function parseSnapshot(body: unknown): BoardSnapshot {
  if (isRecord(body) && Array.isArray(body['rows']) && isRecord(body['prices']))
    return body as unknown as BoardSnapshot; // the server's model, served as typed
  throw new Error('Unexpected /api/board response');
}

function parseChanges(body: unknown): BoardChanges | null {
  return isRecord(body) && typeof body['seq'] === 'number'
    ? (body as unknown as BoardChanges)
    : null;
}

/** The live board; `connected` false while the stream is lost (the browser tries again). */
/** How long a stream the browser gave up on waits before it is opened again. */
export const RETRY_MS = 5000;

export function useBoard(): { board: Board | null; connected: boolean } {
  const [board, setBoard] = useState<Board | null>(null);
  const [connected, setConnected] = useState(true);
  useEffect(() => {
    if (typeof EventSource === 'undefined') {
      // jsdom has none: the snapshot alone.
      const controller = new AbortController();
      apiGet('/board', parseSnapshot, { signal: controller.signal }).then(
        (s) => {
          setBoard(fromSnapshot(s));
        },
        () => {
          setConnected(false);
        },
      );
      return () => {
        controller.abort();
      };
    }
    let source: EventSource;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const open = () => {
      source = new EventSource('/api/board/events');
      source.addEventListener('snapshot', (event: MessageEvent<string>) => {
        setConnected(true);
        setBoard(fromSnapshot(parseSnapshot(JSON.parse(event.data))));
      });
      source.addEventListener('changes', (event: MessageEvent<string>) => {
        setConnected(true);
        const changes = parseChanges(JSON.parse(event.data));
        if (changes !== null) setBoard((b) => applyChanges(b ?? EMPTY_BOARD, changes));
      });
      // A lost connection is retried by the browser; one it gave up on (an HTTP error while
      // the backend restarts) is opened again here, and its first event is a fresh snapshot.
      source.addEventListener('error', () => {
        setConnected(false);
        if (source.readyState === EventSource.CLOSED) retry = setTimeout(open, RETRY_MS);
      });
    };
    open();
    return () => {
      clearTimeout(retry);
      source.close();
    };
  }, []);
  return { board, connected };
}

/** Pause or mute one row (its watcher's symbol); returns when the server has it. */
export async function setBoardRow(
  alertId: string,
  symbol: string,
  body: { paused?: boolean; muted?: boolean },
): Promise<void> {
  await apiPut(
    `/board/${encodeURIComponent(alertId)}/${encodeURIComponent(symbol)}`,
    body,
    () => null,
  );
}
