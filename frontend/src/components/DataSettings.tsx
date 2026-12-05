import { useState } from 'react';

import { useBackUpNow, useBackups, type Backups } from '../api/backups.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';
import { formatBarTime } from './formatClock.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { Button } from './Button.tsx';

function newest(backups: Backups, kind: 'app' | 'bars', zone: string): string {
  const found = backups.backups.find((b) => b.kind === kind);
  return found === undefined ? 'none yet' : formatBarTime(Math.floor(found.time / 60) * 60, zone);
}

/**
 * Settings → Data: the backups (M0, ADR 0091). The backend backs `app.db` up daily and `bars.db`
 * weekly into `data/backups`, and copies `app.db`'s to `BACKUP_DIR`; here the newest of each,
 * the folders, a warning, and Back up now. A restore needs the app closed: a script.
 */
export function DataSettings() {
  const backups = useBackups();
  const zone = useDisplayTimeZone();
  const backUpNow = useBackUpNow();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  const data = backups.data;

  if (data === undefined) {
    return (
      <p className={styles.hint} role="status">
        {backups.isError ? 'Could not read the backups.' : 'Reading the backups…'}
      </p>
    );
  }
  const count = data.backups.length;
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Backups</legend>
      <dl className={styles.facts}>
        <dt>app.db</dt>
        <dd>{newest(data, 'app', zone)}</dd>
        <dt>bars.db</dt>
        <dd>{newest(data, 'bars', zone)}</dd>
        <dt>Kept</dt>
        <dd>
          {count} {count === 1 ? 'backup' : 'backups'} in <code>{data.folder}</code>
        </dd>
        <dt>Second copy</dt>
        <dd>
          {data.mirror === null ? (
            <>
              none (set <code>BACKUP_DIR</code> in <code>.env</code>)
            </>
          ) : (
            <code>{data.mirror}</code>
          )}
        </dd>
      </dl>
      {(data.warning ?? failed) !== null && (
        <p className={styles.warning} role="alert">
          {data.warning ?? failed}
        </p>
      )}
      <Button
        disabled={busy}
        onClick={() => {
          setBusy(true);
          setFailed(null);
          backUpNow()
            .catch((error: unknown) => {
              setFailed(error instanceof Error ? error.message : String(error));
            })
            .finally(() => {
              setBusy(false);
            });
        }}
      >
        {busy ? 'Backing up…' : 'Back up now'}
      </Button>
      <p className={styles.hint}>
        The app backs up <code>app.db</code> once a day and <code>bars.db</code> once a week. To
        restore one, close ChartLab and run <code>.\scripts\restore.ps1</code>.
      </p>
    </fieldset>
  );
}
