import { Fragment, useState } from 'react';

import { useBarsCache, useSettingsStatus } from '../api/dataSettings.ts';
import { forgetLocalLayout, localKeys } from '../store/browserStore.ts';
import { BARS_EVERY, RANGES, type Storage } from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { saveBackupDir } from '../store/settingsSync.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';
import { formatBytes } from './formatBytes.ts';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const HOURS = ['day-old', ...Array.from({ length: 24 }, (_, h) => String(h))];
const HOUR_NAMES = Object.fromEntries(
  HOURS.map((h) => [h, h === 'day-old' ? 'When a day old' : `From ${h.padStart(2, '0')}:00`]),
);
const EVERY_NAMES: Record<Storage['bars_every'], string> = {
  daily: 'Daily',
  weekly: 'Weekly',
  monthly: 'Monthly',
  never: 'Never',
};

/**
 * Settings › Storage (DEF5, ADR 0129), under the backups: what the files take, Clear the bars
 * cache (with Undo), when backups are made and how many kept, the second folder, the limits of a
 * request, and what this browser keeps. Every field applies at once.
 */
export function StorageSettings() {
  const status = useSettingsStatus();
  const storage = useSettingsStore((s) => s.storage);
  const setAll = useSettingsStore((s) => s.set);
  const showToast = useUiStore((s) => s.showToast);
  const bars = useBarsCache();
  const set = (patch: Partial<Storage>) => {
    setAll({ storage: { ...storage, ...patch } });
  };
  const [folder, setFolder] = useState(storage.backup_dir ?? '');
  const [folderError, setFolderError] = useState<string | null>(null);
  // A folder changed from outside (Reset section, an import) replaces what was typed.
  const [savedDir, setSavedDir] = useState(storage.backup_dir);
  if (savedDir !== storage.backup_dir) {
    setSavedDir(storage.backup_dir);
    setFolder(storage.backup_dir ?? '');
    setFolderError(null);
  }
  const [clearError, setClearError] = useState<string | null>(null);
  const [keys, setKeys] = useState(localKeys);
  const s = status.data;

  const saveFolder = () => {
    const dir = folder.trim() === '' ? null : folder.trim();
    if (dir === storage.backup_dir) return;
    setFolderError(null);
    saveBackupDir(dir).then(
      () => {
        showToast(dir === null ? 'No second backup folder.' : `Backups also go to ${dir}.`);
      },
      (error: unknown) => {
        setFolderError(error instanceof Error ? error.message : String(error));
      },
    );
  };
  const clear = () => {
    setClearError(null);
    bars.clear().then(
      (done) => {
        showToast(`Cleared ${format(done.bars, 'count')} bars.`, () => {
          bars.undo().then(
            (back) => {
              showToast(
                back.bars > 0
                  ? `Put ${format(back.bars, 'count')} bars back.`
                  : 'Nothing to put back: ChartLab started again since the clear.',
              );
            },
            (error: unknown) => {
              setClearError(error instanceof Error ? error.message : String(error));
            },
          );
        });
      },
      (error: unknown) => {
        setClearError(error instanceof Error ? error.message : String(error));
      },
    );
  };
  const total = keys.reduce((sum, k) => sum + k.bytes, 0);

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>On disk</legend>
        {s === undefined ? (
          <p className={styles.hint} role="status">
            {status.isError ? 'Could not read the sizes.' : 'Reading the sizes…'}
          </p>
        ) : (
          <dl className={styles.facts}>
            <dt>app.db</dt>
            <dd>{formatBytes(s.sizes.app_db)}</dd>
            <dt>bars.db</dt>
            <dd>{formatBytes(s.sizes.bars_db)}</dd>
            <dt>Backups</dt>
            <dd>{formatBytes(s.sizes.backups)}</dd>
          </dl>
        )}
        {clearError !== null && (
          <p className={styles.warning} role="alert">
            {clearError}
          </p>
        )}
        <Button
          onClick={() => {
            askFirst(
              {
                title: 'Clear the bars cache?',
                message:
                  'The bars that can be downloaded again go; Yahoo’s old intraday bars, a stopped symbol’s daily ones, strategies, accounts and settings stay. Undo in the next message puts them back.',
                confirmLabel: 'Clear the bars cache',
                run: clear,
              },
              true,
            );
          }}
        >
          Clear the bars cache
        </Button>
        <p className={styles.hint}>
          <code>bars.db</code> keeps its size until the next start; the space then goes to new bars.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Backup policy</legend>
        <SettingChoice
          id="storage-hour"
          label="Back app.db up"
          value={storage.backup_hour === null ? 'day-old' : String(storage.backup_hour)}
          all={HOURS}
          names={HOUR_NAMES}
          onChange={(h) => {
            set({ backup_hour: h === 'day-old' ? null : Number(h) });
          }}
        />
        <div className={styles.fields}>
          {(['keep_daily', 'keep_weekly', 'keep_monthly'] as const).map((k) => (
            <NumberField
              key={k}
              label={`Keep ${k.slice(5)}`}
              kind="count"
              value={storage[k]}
              min={RANGES[k][0]}
              max={RANGES[k][1]}
              step={1}
              onCommit={(v) => {
                set({ [k]: Math.round(v) });
              }}
            />
          ))}
        </div>
        <SettingChoice
          id="storage-bars"
          label="Back bars.db up"
          value={storage.bars_every}
          all={BARS_EVERY}
          names={EVERY_NAMES}
          onChange={(bars_every) => {
            set({ bars_every });
          }}
        />
        <NumberField
          label="Keep bars.db backups"
          kind="count"
          value={storage.bars_keep}
          min={RANGES.bars_keep[0]}
          max={RANGES.bars_keep[1]}
          step={1}
          onCommit={(v) => {
            set({ bars_keep: Math.round(v) });
          }}
        />
        <div className={`${panel.field} ${styles.wide}`}>
          <label htmlFor="storage-folder" className={panel.label}>
            Second backup folder
          </label>
          <input
            id="storage-folder"
            className={panel.control}
            value={folder}
            placeholder={s?.defaults.backup_dir ?? 'D:\\ChartLab backups'}
            aria-invalid={folderError !== null}
            onChange={(event) => {
              setFolder(event.target.value);
              setFolderError(null);
            }}
            onBlur={saveFolder}
            onKeyDown={(event) => {
              if (event.key === 'Enter') saveFolder();
            }}
          />
          {folderError !== null && (
            <p className={panel.error} role="alert">
              {folderError}
            </p>
          )}
        </div>
        <p className={styles.hint}>
          An absolute folder outside the data folder that ChartLab can write to (another disk is
          best). Empty: <code>BACKUP_DIR</code> from <code>.env</code>
          {s?.defaults.backup_dir == null ? ' (not set)' : ''}.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Limits</legend>
        <div className={styles.fields}>
          <NumberField
            label="Memory a request may use (GB)"
            text="Memory a request may use"
            unit="GB"
            value={storage.memory_gb}
            min={RANGES.memory_gb[0]}
            max={RANGES.memory_gb[1]}
            step={0.5}
            onCommit={(v) => {
              set({ memory_gb: v });
            }}
          />
          <NumberField
            label="Bars a strategy run reads"
            kind="count"
            value={storage.history_bars}
            min={RANGES.history_bars[0]}
            max={RANGES.history_bars[1]}
            step={50_000}
            onCommit={(v) => {
              set({ history_bars: Math.round(v) });
            }}
          />
        </div>
        <p className={styles.hint}>
          A new run reads its newest bars up to this and records the number; a saved run keeps its
          own.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>This browser</legend>
        <dl className={styles.facts} aria-label="Kept in this browser">
          {keys.map((k) => (
            <Fragment key={k.key}>
              <dt>
                <code>{k.key}</code>
              </dt>
              <dd>{formatBytes(k.bytes)}</dd>
            </Fragment>
          ))}
          <dt>In all</dt>
          <dd>{formatBytes(total)}</dd>
        </dl>
        <Button
          onClick={() => {
            askFirst(
              {
                title: 'Forget the local layout state?',
                message:
                  'Panel widths, folds and the last Equity worlds result go; settings and layouts stay. Undo in the next message puts them back.',
                confirmLabel: 'Forget local layout state',
                run: () => {
                  const undo = forgetLocalLayout();
                  setKeys(localKeys());
                  showToast('Local layout state forgotten.', () => {
                    undo();
                    setKeys(localKeys());
                  });
                },
              },
              true,
            );
          }}
        >
          Forget local layout state
        </Button>
      </fieldset>
    </>
  );
}
