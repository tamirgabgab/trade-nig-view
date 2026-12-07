import type { RiskTail } from '../api/risk.ts';
import { format } from './formatNumber.ts';
import styles from './ForecastPanel.module.css';
import { riskHorizonLabel, type RiskView } from './riskView.ts';

/** The side, horizon and confidence the VaR is read at (the Risk tab's card and its details). */
export function RiskControls({
  view,
  horizons,
  levels,
  onChange,
}: {
  view: RiskView;
  horizons: readonly string[];
  /** The confidences offered: Settings › Calculations' VaR levels (DEF6). */
  levels: readonly number[];
  onChange: (view: RiskView) => void;
}) {
  return (
    <>
      <label className={styles.field}>
        Side
        <select
          value={view.side}
          onChange={(event) => {
            const side: RiskTail = event.target.value === 'short' ? 'short' : 'long';
            onChange({ ...view, side });
          }}
        >
          <option value="long">Long (a fall)</option>
          <option value="short">Short (a rise)</option>
        </select>
      </label>
      <label className={styles.field}>
        Horizon
        <select
          value={view.horizon}
          onChange={(event) => {
            onChange({ ...view, horizon: event.target.value });
          }}
        >
          {horizons.map((h) => (
            <option key={h} value={h}>
              {riskHorizonLabel(h)}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        Confidence
        <select
          value={view.level}
          onChange={(event) => {
            onChange({ ...view, level: Number(event.target.value) });
          }}
        >
          {levels.map((l) => (
            <option key={l} value={l}>
              {format(l, 'fraction')}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
