import panel from './IndicatorSettingsPanel.module.css';
import { format } from './formatNumber.ts';
import { NumberField } from './NumberField.tsx';
import {
  COOLDOWNS,
  INDICATOR_CHECKS,
  PRICE_CHECKS,
  SCREEN_REFRESHES,
  type AlertKnobs,
  type ScanKnobs,
} from './scanView.ts';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

/**
 * Settings › Day trading › Scan and Alerts (DT6, DT7, ADR 0127): the ORB scan's range, volume
 * check, side, ranking and symbols; what a new alert of the plan and the clock starts with.
 */
export function ScanAlertSettingsFields({
  scan,
  alerts,
  editScan,
  editAlerts,
}: {
  scan: ScanKnobs;
  alerts: AlertKnobs;
  editScan: (change: Partial<ScanKnobs>) => void;
  editAlerts: (change: Partial<AlertKnobs>) => void;
}) {
  type Timing = 'price_check_s' | 'indicator_check_s' | 'cooldown_s' | 'screen_refresh_s';
  const seconds = (id: string, label: string, key: Timing, all: readonly number[]) => (
    <SettingChoice
      id={`settings-${id}`}
      label={label}
      value={String(alerts[key])}
      all={all.map(String)}
      names={Object.fromEntries(all.map((v) => [String(v), `${format(v, 'count')} s`]))}
      onChange={(v) => {
        editAlerts({ [key]: Number(v) });
      }}
    />
  );
  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Scan</legend>
        <NumberField
          label="Opening range (minutes)"
          kind="count"
          value={scan.minutes}
          min={5}
          max={390}
          step={5}
          inline
          onCommit={(v) => {
            editScan({ minutes: Math.round(v) });
          }}
        />
        <NumberField
          label="Volume multiple (0: off)"
          text="Volume multiple"
          unit="×"
          value={scan.volume_x ?? 0}
          min={0}
          max={100}
          step={0.5}
          inline
          onCommit={(v) => {
            editScan({ volume_x: v === 0 ? null : v });
          }}
        />
        <div className={`${panel.field} ${styles.wide}`}>
          <label htmlFor="settings-scan-rank" className={panel.label}>
            Rank by
          </label>
          <select
            id="settings-scan-rank"
            className={panel.control}
            value={scan.rank}
            onChange={(event) => {
              editScan({
                rank: event.target.value === 'dollar_volume' ? 'dollar_volume' : 'relative_volume',
              });
            }}
          >
            <option value="relative_volume">Relative volume</option>
            <option value="dollar_volume">Dollar volume today</option>
          </select>
        </div>
        <NumberField
          label="Relative volume over (days)"
          kind="count"
          value={scan.rank_days}
          min={2}
          max={250}
          step={5}
          inline
          onCommit={(v) => {
            editScan({ rank_days: Math.round(v) });
          }}
        />
        <NumberField
          label="Liquidity minimum $ a day (0: off)"
          text="Liquidity minimum"
          unit="$"
          kind="money"
          value={scan.min_dollar_volume ?? 0}
          min={0}
          max={1e12}
          step={1_000_000}
          inline
          onCommit={(v) => {
            editScan({ min_dollar_volume: v === 0 ? null : v });
          }}
        />
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={scan.universe}
            onChange={(event) => {
              editScan({ universe: event.target.checked });
            }}
          />
          Scan the universe (not the open watchlist)
        </label>
        <p className={styles.hint}>
          The range is the first minutes of the session on 5m bars; a trigger is a 5m close beyond
          it inside the pre-trade check’s entry window. The liquidity minimum is the mean daily
          dollar volume of the days the ranking reads.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Alerts</legend>
        <NumberField
          label="Re-arm when the price is back by %"
          text="Re-arm distance"
          unit="%"
          value={alerts.rearm_pct}
          min={0}
          max={20}
          step={0.1}
          inline
          onCommit={(v) => {
            editAlerts({ rearm_pct: v });
          }}
        />
        <NumberField
          label="% move from yesterday's close"
          text="% move"
          unit="%"
          value={alerts.move_pct}
          above={0}
          max={100}
          step={0.5}
          inline
          onCommit={(v) => {
            editAlerts({ move_pct: v });
          }}
        />
        <NumberField
          label="Flat-by alert, minutes before"
          kind="count"
          value={alerts.flat_by_lead_min}
          min={0}
          max={120}
          step={1}
          inline
          onCommit={(v) => {
            editAlerts({ flat_by_lead_min: Math.round(v) });
          }}
        />
        <NumberField
          label="Opening bell, minutes after the open"
          kind="count"
          value={alerts.bell_after_min}
          min={0}
          max={120}
          step={1}
          inline
          onCommit={(v) => {
            editAlerts({ bell_after_min: Math.round(v) });
          }}
        />
        <p className={styles.hint}>
          What a new alert starts with: an alert keeps the values it was made with.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Alert checks</legend>
        {seconds('alerts-price-check', 'Price check every', 'price_check_s', PRICE_CHECKS)}
        {seconds(
          'alerts-indicator-check',
          'Indicator check every',
          'indicator_check_s',
          INDICATOR_CHECKS,
        )}
        {seconds('alerts-cooldown', 'An Every alert again after', 'cooldown_s', COOLDOWNS)}
        {seconds('alerts-screen', 'Screen refresh every', 'screen_refresh_s', SCREEN_REFRESHES)}
        <NumberField
          label="Firings kept in the history"
          kind="count"
          value={alerts.history_size}
          min={50}
          max={1_000}
          step={50}
          inline
          onCommit={(v) => {
            editAlerts({ history_size: Math.round(v) });
          }}
        />
        <NumberField
          label="Delete dated alerts after, days"
          kind="count"
          value={alerts.expired_days}
          min={1}
          max={90}
          step={1}
          inline
          onCommit={(v) => {
            editAlerts({ expired_days: Math.round(v) });
          }}
        />
        <p className={styles.hint}>
          The backend checks the prices, the indicators and the cooldown at each step; the screen
          reads the firings every refresh. A lower history drops the oldest firings at the next one;
          a dated alert goes this many days after its date.
        </p>
      </fieldset>
    </>
  );
}
