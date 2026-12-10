import { create } from 'zustand';

type Side = 'long' | 'short' | 'both';

interface DeskState {
  /** Size & check's account: '' reads Settings, else a paper account's id. */
  accountId: string;
  /** Size & check's "Enter now, at the market". */
  market: boolean;
  /** The Scan tab's side and universe; null: Settings' until changed there. */
  scanSide: Side | null;
  scanUniverse: boolean | null;
  set: (change: Partial<Omit<DeskState, 'set'>>) => void;
}

/**
 * The choices a tab's form makes that the Desk's steps read too (DT14, ADR 0135): one trade, so
 * the Size & check and Scan tabs and the Desk ask the server the same thing. Not stored.
 */
export const useDeskStore = create<DeskState>()((set) => ({
  accountId: '',
  market: true,
  scanSide: null,
  scanUniverse: null,
  set,
}));
