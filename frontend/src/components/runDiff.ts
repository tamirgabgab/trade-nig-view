import type { Metrics } from '../api/backtest.ts';
import type { SavedRun } from '../api/savedRuns.ts';
import { amountsHidden, format, HIDDEN } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';

/** A bar time as UTC seconds: a 'YYYY-MM-DD' day at its midnight, epoch seconds as they are. */
export const toSeconds = (t: string | number): number =>
  typeof t === 'number' ? t : Date.parse(`${t}T00:00:00Z`) / 1000;

/** A run's equity as the cumulative return from its capital (0.1: +10%), at each bar's time:
 *  runs of other capitals, symbols or bars share one axis (XY2). */
export function cumulative(
  time: readonly (string | number)[],
  equity: readonly number[],
  capital: number,
): { x: number[]; y: number[] } {
  return { x: time.map(toSeconds), y: equity.map((e) => e / capital - 1) };
}

/** The rows compared, each with the difference B − A in the row's own unit (a fraction's in
 *  points of %); `plain`: its difference is not a gain or a loss (no colour). */
export const COMPARE_ROWS: {
  label: string;
  value: (m: Metrics) => number | null;
  kind: 'fraction' | 'ratio' | 'money' | 'count';
  plain?: true;
}[] = [
  { label: 'Net profit', value: (m) => m.net_profit, kind: 'money' },
  { label: 'Net annual return', value: (m) => m.cagr, kind: 'fraction' },
  { label: 'Total return', value: (m) => m.total_return, kind: 'fraction' },
  { label: 'Max drawdown', value: (m) => m.max_drawdown, kind: 'fraction' },
  { label: 'Sharpe', value: (m) => m.sharpe, kind: 'ratio' },
  { label: 'Sortino', value: (m) => m.sortino, kind: 'ratio' },
  { label: 'Trades', value: (m) => m.trades, kind: 'count', plain: true },
  { label: 'Win rate', value: (m) => m.win_rate, kind: 'fraction' },
  { label: 'Profit factor', value: (m) => m.profit_factor, kind: 'ratio' },
  { label: 'Exposure', value: (m) => m.exposure, kind: 'fraction', plain: true },
];

export const difference = (a: number | null, b: number | null): number | null =>
  a === null || b === null ? null : b - a;

interface Fact {
  raw: unknown;
  text: string;
}

/** Every leaf of a JSON value by its dotted path ('settings.capital'); a list is one leaf. */
function leaves(value: unknown, at = '', out = new Map<string, Fact>()): Map<string, Fact> {
  if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
    for (const [k, v] of Object.entries(value)) leaves(v, at === '' ? k : `${at}.${k}`, out);
  } else if (at !== '') {
    // The capital, and a size in units or money: the user's own (QW5).
    const yours = amountsHidden() && /(capital|sizing\.value)$/.test(at);
    const text = typeof value === 'number' ? format(value, 'number') : JSON.stringify(value);
    out.set(at, { raw: value, text: yours ? HIDDEN : text });
  }
  return out;
}

/** What differs between two runs: every setting of their requests (symbol, interval, dates,
 *  costs, the strategy's rules), a Python file edited between them, and the bars they ran on (the
 *  same request on a cache that grew since). Compared as sent, written as the screen writes them,
 *  unless that hides the difference (0.005 and 0.008 are both 0.01): then as typed. Missing: '—'. */
export function runDiff(a: SavedRun, b: SavedRun): { key: string; a: string; b: string }[] {
  const facts = (r: SavedRun) => {
    const s = r.row.summary;
    const all = leaves(r.request);
    const put = (key: string, text: string) => all.set(key, { raw: text, text });
    put('bars', format(s.bars, 'count'));
    put('first bar', String(s.first));
    put('last bar', String(s.last));
    if (s.code !== null) put('python file', s.code);
    return all;
  };
  const [fa, fb] = [facts(a), facts(b)];
  const keys = [...new Set([...fa.keys(), ...fb.keys()])];
  return keys.flatMap((key) => {
    const [x, y] = [fa.get(key), fb.get(key)];
    if (JSON.stringify(x?.raw) === JSON.stringify(y?.raw)) return [];
    const typed = x?.text === y?.text;
    const text = (f: Fact | undefined) =>
      f === undefined ? '—' : typed && f.text !== HIDDEN ? String(f.raw) : f.text;
    return [{ key, a: text(x), b: text(y) }];
  });
}

/** A saved run's name in a list or a heading: the name it was kept under, else its strategy's,
 *  with its symbol and bars. */
export const runTitle = (row: SavedRun['row']): string =>
  `${row.name ?? row.summary.strategy} · ${symbolName(row.summary.symbol)} ${row.summary.interval}`;
