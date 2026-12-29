import { useState } from 'react';

import { useBackUpNow, useBackups, useSealOldCopies, type Backups } from '../api/backups.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';
import { formatBarTime } from './formatClock.ts';
import { format } from './formatNumber.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { Button } from './Button.tsx';

function newest(backups: Backups, kind: 'app' | 'bars', zone: string): string {
  const found = backups.backups.find((b) => b.kind === kind);
  return found === undefined ? 'none yet' : formatBarTime(Math.floor(found.time / 60) * 60, zone);
}

/**
 * Settings → Data: the backups (M0, ADR 0091). The backend backs `app.db` up daily and `bars.db`
 * weekly into `data/backups`, and copies `app.db`'s to `BACKUP_DIR`; here the newest of each,
 * the folders, a warning, and Back up now; the second folder's plain copies are encrypted on a
 * click (DH1). A restore needs the app closed: a script.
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
  // Without a password the next copy is plain, unless encrypted ones are there: then it stops, and
  // the warning below says so.
  const readable = data.plain > 0 || (!data.encrypts && data.sealed === 0);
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
            'none (Second backup folder below)'
          ) : (
            <>
              <code>{data.mirror}</code>,{' '}
              {data.encrypts || !readable ? 'encrypted' : 'not encrypted'}
            </>
          )}
        </dd>
      </dl>
      {(data.warning ?? failed) !== null && (
        <p className={styles.warning} role="alert">
          {data.warning ?? failed}
        </p>
      )}
      {data.mirror !== null && !data.encrypts && readable && (
        <p className={styles.warning}>
          Anyone who opens the second folder can read the copies there: your holdings, trades and
          notes. Run <code>.\scripts\backup-password.ps1</code> to encrypt them.
        </p>
      )}
      {data.encrypts && data.plain > 0 && <PlainCopies count={data.plain} />}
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
        restore one, close ChartLab and run <code>.\scripts\restore.ps1</code> (with{' '}
        <code>-Folder</code> from the second folder).
      </p>
    </fieldset>
  );
}

/** The copies made before there was a password: each is deleted once its encrypted one opened. */
function PlainCopies({ count }: { count: number }) {
  const seal = useSealOldCopies();
  return (
    <>
      <p className={styles.warning}>
        {count === 1
          ? 'An older copy in the second folder is not encrypted.'
          : `${format(count, 'count')} older copies in the second folder are not encrypted.`}
      </p>
      {seal.error !== null && (
        <p className={styles.warning} role="alert">
          {seal.error.message}
        </p>
      )}
      <Button
        disabled={seal.isPending}
        title="Each one is deleted only after its encrypted copy was opened and compared"
        onClick={() => {
          seal.mutate();
        }}
      >
        {seal.isPending ? 'Encrypting…' : 'Encrypt the old copies'}
      </Button>
    </>
  );
}
