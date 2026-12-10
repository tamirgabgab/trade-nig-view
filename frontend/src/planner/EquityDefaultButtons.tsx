import { Button } from '../components/Button.tsx';
import { firstPanel, useChartStore } from '../store/chartStore.ts';
import {
  PANEL_FIELDS,
  PANEL_PATHS,
  PLAN_FIELDS,
  PLAN_PATHS,
  withEquity,
  writeEquity,
} from '../store/equityFollow.ts';
import { EQUITY_SETTINGS_DEFAULTS } from '../store/equitySettings.ts';
import { useEquityStore } from '../store/equityStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/**
 * "Save as my default" and "Reset to app default" of an Equity screen (DEF9, ADR 0137): one pair
 * a screen. The Planner's Equity tab writes its base, start, ESPP, RSU and Worlds (not the
 * stocks, the salary or the savings) into Settings › Equity, and they follow it again; the chart's
 * Equity compare panel writes its Compare and Sweep, and Reset also puts the panel's back. Whole
 * numbers are rounded; a value Settings does not take is not saved, and stays the screen's own.
 */
export function EquityDefaultButtons({ screen }: { screen: 'plan' | 'panel' }) {
  const write = (save: boolean) => {
    const { equity, set } = useSettingsStore.getState();
    const year = new Date().getFullYear();
    let refused: string[];
    if (screen === 'plan') {
      const out = writeEquity(
        equity,
        useEquityStore.getState(),
        PLAN_PATHS,
        PLAN_FIELDS,
        year,
        !save,
      );
      set({ equity: out.settings });
      useEquityStore.getState().refollow(out.taken);
      refused = out.refused;
    } else {
      const panel = useChartStore.getState().equityCompare ?? firstPanel();
      const out = writeEquity(equity, panel, PANEL_PATHS, PANEL_FIELDS, year, !save);
      set({ equity: out.settings });
      if (!save) {
        const back = withEquity(panel, out.taken, PANEL_FIELDS, EQUITY_SETTINGS_DEFAULTS, year);
        useChartStore.getState().setEquityCompare(back);
      }
      refused = out.refused;
    }
    const message = !save
      ? 'Back to the app’s default.'
      : refused.length > 0
        ? 'Saved as my default, but for a value out of Settings › Equity’s range.'
        : 'Saved as my default; also in Settings › Equity.';
    useUiStore.getState().showToast(message);
  };
  return (
    <div>
      <Button
        size="sm"
        onClick={() => {
          write(true);
        }}
      >
        Save as my default
      </Button>{' '}
      <Button
        size="sm"
        onClick={() => {
          write(false);
        }}
      >
        Reset to app default
      </Button>
    </div>
  );
}
