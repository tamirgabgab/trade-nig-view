import { useDiagnostics } from '../api/privacy.ts';
import { chartLibraryVersion } from '../chart/libraryVersion.ts';
import { savedNow } from '../store/settingsSync.ts';
import { useUiStore } from '../store/uiStore.ts';
import { ATTRIBUTION, LICENSE_URL, TRADINGVIEW_URL } from './attribution.ts';
import { Button } from './Button.tsx';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';

/**
 * Settings › About: the versions, the commit and app.db's schema version (AB3, ADR 0176), the data folder and Copy diagnostics (DEF11, ADR 0141: the keys
 * as yes or no only), and the chart library's attribution, its link and its licence (ADR 0101).
 */
export function AboutSettings() {
  const diagnostics = useDiagnostics();
  const showToast = useUiStore((s) => s.showToast);
  const d = diagnostics.data;
  const copy = async () => {
    await savedNow(); // the last change too
    const read = await diagnostics.refetch();
    if (read.isError || read.data === undefined) {
      useUiStore.getState().showError('Could not read the diagnostics: is the backend running?');
      return;
    }
    const text = JSON.stringify({ ...read.data, lightweight_charts: chartLibraryVersion }, null, 2);
    try {
      // `navigator.clipboard` is missing outside a secure context (the app opened by its LAN IP).
      await navigator.clipboard.writeText(text);
      showToast('Copied the diagnostics (no key is in them)');
    } catch {
      useUiStore.getState().showError('Could not copy the diagnostics (clipboard not available)');
    }
  };

  return (
    <div className={styles.about}>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Versions</legend>
        <dl className={styles.versions}>
          <dt>ChartLab</dt>
          <dd>{d?.app ?? '…'}</dd>
          <dt>Python</dt>
          <dd>{d?.python ?? '…'}</dd>
          <dt>Lightweight Charts</dt>
          <dd>{chartLibraryVersion}</dd>
          <dt>Commit</dt>
          <dd>
            <code>{d?.commit.slice(0, 12) ?? '…'}</code>
          </dd>
          <dt>app.db schema</dt>
          <dd>{d === undefined ? '…' : format(d.app_db_version, 'count')}</dd>
          <dt>Data folder</dt>
          <dd>
            <code>{d?.data_dir ?? '…'}</code>
          </dd>
        </dl>
        <div>
          <Button onClick={() => void copy()}>Copy diagnostics</Button>
        </div>
        <p className={styles.hint}>
          The versions, the data folder, which keys are set (yes or no, never a key) and the
          settings that differ from the defaults, to paste into a bug report.
        </p>
      </fieldset>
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
