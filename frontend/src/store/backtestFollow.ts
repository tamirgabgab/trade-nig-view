import { formCosts } from './calcSettings.ts';
import { useSettingsStore, type SettingsState } from './settingsStore.ts';
import { useStrategyStore } from './strategyStore.ts';

/**
 * The Strategy form follows Settings › Backtests until a cost is typed (DEF6, ADR 0131): at the
 * start and on each change. The commission follows the chart's symbol too, a coin's or a
 * stock's, so the tab sets it (`StrategyBacktest`). Returns the unsubscribe.
 */
export function startBacktestFollow(): () => void {
  const follow = (b: SettingsState['backtests']) => {
    const s = useStrategyStore.getState();
    if (s.settingsTyped) return;
    const costs = formCosts(b, false);
    useStrategyStore.setState({
      settings: { ...s.settings, ...costs, cost_pct: s.settings.cost_pct },
    });
  };
  follow(useSettingsStore.getState().backtests);
  return useSettingsStore.subscribe((now, before) => {
    if (now.backtests !== before.backtests) follow(now.backtests);
  });
}
