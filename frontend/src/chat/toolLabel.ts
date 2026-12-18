/** The tools whose name a row reads otherwise (the rest: the name, with spaces). */
const NAMES: Record<string, string> = {
  backtest_runs: 'saved backtest runs',
  backtest_run: 'saved backtest run',
  alerts: 'alerts and watchers',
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
