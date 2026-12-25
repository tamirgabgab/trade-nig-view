import { format } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';

/** Symbols in a sentence: by name up to three, then how many. */
export const pickedNames = (symbols: readonly string[]): string =>
  symbols.length > 3
    ? `${format(symbols.length, 'count')} symbols`
    : symbols.map(symbolName).join(', ');
