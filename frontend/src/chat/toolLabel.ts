/** The name of each tool as a conversation's row reads it (XY9: "read: AAPL 1D bars"). */
const NAMES: Record<string, string> = {
  watchlists: 'watchlists',
  quotes: 'quotes',
  bars: 'bars',
  indicator: 'indicator',
  backtest_runs: 'saved backtest runs',
  backtest_run: 'saved backtest run',
  journal: 'journal',
  alerts: 'alerts and watchers',
  screen_fields: 'screener fields',
  calendar: 'calendar',
  news: 'news',
  paper_accounts: 'paper accounts',
  learn_pages: 'guide index',
  learn_page: 'guide page',
};

/** "read: AAPL 1D bars", "read: rsi guide page", "read: quotes of AAPL, MSFT". */
export function toolLabel(name: string, input: Record<string, unknown> | null | undefined): string {
  const i = input ?? {};
  const words = ['symbol', 'interval', 'id', 'slug', 'run_id']
    .map((k) => i[k])
    .filter((v): v is string | number => typeof v === 'string' || typeof v === 'number')
    .map(String);
  const symbols = Array.isArray(i['symbols']) ? (i['symbols'] as unknown[]).map(String) : [];
  const what = NAMES[name] ?? name.replace(/_/g, ' ');
  const of = symbols.length > 0 ? ` of ${symbols.join(', ')}` : '';
  return `read: ${[...words, what].join(' ')}${of}`;
}
