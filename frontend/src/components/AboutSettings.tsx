import { ATTRIBUTION, LICENSE_URL, TRADINGVIEW_URL } from './attribution.ts';
import styles from './SettingsDialog.module.css';

/** Settings › About: the chart library's attribution, its link and its licence (ADR 0101). */
export function AboutSettings() {
  return (
    <div className={styles.about}>
      <p>
        ChartLab draws its charts with TradingView Lightweight Charts, an open-source library by
        TradingView.
      </p>
      <p className={styles.notice}>{ATTRIBUTION}</p>
      <p>
        <a href={TRADINGVIEW_URL} target="_blank" rel="noreferrer">
          tradingview.com
        </a>
        {' · '}
        <a href={LICENSE_URL} target="_blank" rel="noreferrer">
          Apache License, Version 2.0
        </a>
      </p>
      <p>
        ChartLab is not affiliated with TradingView; “TradingView” is a trademark of TradingView,
        Inc. Nothing in ChartLab is financial advice.
      </p>
    </div>
  );
}
