import { STORAGE_DEFAULTS } from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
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
});
