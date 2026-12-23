/**
 * The one name a symbol goes by on screen (FL1, ADR 0245): SPX for ^GSPC, BTC for BTC-USD, whatever
 * screen it is on. A module value like the number and date settings, so a sentence, a title or a
 * plain function can say it too. App reads the symbols, so a new list renders every name again.
 * What the user typed (the Portfolio, the Planner), input fields, addresses and CSV files keep the
 * data's own ticker.
 */
let names: ReadonlyMap<string, string> = new Map();

export function setSymbolNames(symbols: readonly { symbol: string; display: string }[]): void {
  names = new Map(symbols.map((s) => [s.symbol, s.display]));
}

/** The symbol's short name; the ticker while the list loads, and for a symbol it does not have. */
export const symbolName = (symbol: string): string => names.get(symbol) ?? symbol;
