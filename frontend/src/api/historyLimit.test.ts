import { STORAGE_DEFAULTS } from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { backtestKey } from './backtest.ts';
import { postedKey } from './evaluate.ts';
import { withHistory } from './historyLimit.ts';

describe('withHistory (DEF5)', () => {
  afterEach(() => {
    useSettingsStore.setState({ storage: STORAGE_DEFAULTS });
  });

  it('leaves a run at the default limit as it was, so a saved request reads the same', () => {
    expect(withHistory({ symbol: 'SPY' })).toEqual({ symbol: 'SPY' });
  });

  it('adds Settings’ limit when it is not the default', () => {
    useSettingsStore.setState({ storage: { ...STORAGE_DEFAULTS, history_bars: 100_000 } });
    expect(withHistory({ symbol: 'SPY' })).toEqual({ symbol: 'SPY', history_limit: 100_000 });
  });

  it('keys a run by the limit only when it is not the default: another limit runs again', () => {
    const query = { symbol: 'SPY' } as never;
    expect(backtestKey(query)).toEqual(['backtest', query]);
    expect(postedKey('/evaluate/sweep', query, true)).toEqual(['posted', '/evaluate/sweep', query]);
    useSettingsStore.setState({ storage: { ...STORAGE_DEFAULTS, history_bars: 100_000 } });
    expect(backtestKey(query)).toEqual(['backtest', query, 100_000]);
    expect(postedKey('/evaluate/sweep', query, true)).toEqual([
      'posted',
      '/evaluate/sweep',
      query,
      100_000,
    ]);
    expect(postedKey('/watchlist', query)).toEqual(['posted', '/watchlist', query]);
  });
});
