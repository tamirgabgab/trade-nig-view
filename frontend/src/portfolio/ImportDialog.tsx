import { useEffect, useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  fileBase64,
  previewImport,
  useCommitImport,
  useLedgerMappings,
  useSaveMapping,
  type ColumnMapping,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerImported,
  type KindValue,
  type LedgerPreview,
  type MappedField,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { format, plural } from '../components/formatNumber.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import planner from '../planner/Planner.module.css';
import {
  CURRENCIES,
  FIELD_LABELS,
  FIELDS,
  guessMapping,
  IMPORTED_KINDS,
  KIND_LABELS,
  kindValues,
  money,
  rowsText,
} from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** The preview shows this many rows (the import saves them all). */
const SHOWN = 200;
const EMPTY: ColumnMapping = { columns: {}, day_first: true, currency: 'ILS', agorot: false };

interface Loaded {
  name: string;
  content: string;
}

/** Import a broker's CSV: pick the file, map its columns (kept by name), read the preview, then
 *  import the valid rows as one import, undone as one. A row the ledger has already is left out
 *  unless it is marked (UI2). The file's text is data. */
export function ImportDialog({
  accounts,
  account: first,
  onClose,
}: {
  accounts: LedgerAccount[];
  account: number;
  onClose: (done?: LedgerImported) => void;
}) {
  const [account, setAccount] = useState(first);
  const [file, setFile] = useState<Loaded | null>(null);
  const [mapping, setMapping] = useState<ColumnMapping>(EMPTY);
  /** The lines to import though the ledger has them. */
  const [keep, setKeep] = useState<number[]>([]);
  /** Every row in the preview, not only the first. */
  const [all, setAll] = useState(false);
  const [preview, setPreview] = useState<LedgerPreview | null>(null);
  /** What the preview is of: another file, mapping or account is not imported before its own. */
  const [of, setOf] = useState<readonly unknown[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const [saveAs, setSaveAs] = useState('');
  const mappings = useLedgerMappings();
  const save = useSaveMapping();
  const commit = useCommitImport();
  const ref = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (file === null) return;
    let live = true;
    const { name, content } = file;
    previewImport({ account_id: account, file_name: name, content, mapping, keep })
      .then((found) => {
        if (!live) return;
        setPreview(found);
        setOf([file, mapping, account, keep]);
        setProblem(null);
        // A new file starts from the headers' guess when nothing is mapped yet.
        if (Object.keys(mapping.columns).length === 0) {
          const columns = guessMapping(found.headers);
          if (Object.keys(columns).length > 0) setMapping({ ...mapping, columns });
        }
      })
      .catch((e: unknown) => {
        if (live) setProblem(errorText(e));
      });
    return () => {
      live = false;
    };
  }, [file, mapping, account, keep]);

  const column = (field: MappedField, header: string) => {
    const columns = Object.entries(mapping.columns).filter(([f]) => f !== field);
    if (header !== '') columns.push([field, header]);
    setMapping({ ...mapping, columns: Object.fromEntries(columns) });
  };
  const kind = (value: string, to: string) => {
    const kinds = Object.entries(mapping.kinds ?? {}).filter(([v]) => v !== value);
    if (to !== '') kinds.push([value, to as KindValue]);
    setMapping({ ...mapping, kinds: Object.fromEntries(kinds) });
  };
  const headers = preview?.headers ?? [];
  const valid = preview?.valid ?? 0;
  const known = preview?.rows.filter((r) => r.known).length ?? 0;
  const read = [file, mapping, account, keep].every((now, i) => of[i] === now);
  const values = preview === null ? [] : kindValues(preview, mapping);
  const error = problem ?? commit.error?.message ?? save.error?.message ?? null;

  return (
    <ModalShell
      title="Import CSV"
      onClose={() => {
        onClose();
      }}
      initialFocus={ref}
      className={styles.dialog}
      guide="guide-portfolio#importing-a-csv"
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          if (file === null) return;
          commit.mutate(
            { account_id: account, file_name: file.name, content: file.content, mapping, keep },
            {
              onSuccess: (done) => {
                onClose(done);
              },
            },
          );
        }}
      >
        <label className={styles.field}>
          Account
          <select
            value={account}
            onChange={(e) => {
              setAccount(Number(e.target.value));
              setKeep([]);
            }}
          >
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Saved mapping
          <select
            value=""
            onChange={(e) => {
              const found = mappings.data?.[e.target.value];
              if (found !== undefined) setMapping(found);
            }}
          >
            <option value="">Pick one…</option>
            {Object.keys(mappings.data ?? {}).map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <label className={`${styles.field} ${styles.wide}`}>
          CSV file (UTF-8 or Windows-1255; save an Excel file as CSV first)
          <input
            ref={ref}
            type="file"
            accept=".csv,.txt,text/csv"
            onChange={(e) => {
              const picked = e.target.files?.[0];
              if (picked === undefined) return;
              void fileBase64(picked).then((content) => {
                setFile({ name: picked.name, content });
                setKeep([]);
              });
            }}
          />
        </label>
        {preview !== null && (
          <>
            {FIELDS.map((field) => (
              <label key={field} className={styles.field}>
                {FIELD_LABELS[field]}
                <select
                  dir="auto"
                  aria-label={`${FIELD_LABELS[field]} column`}
                  value={mapping.columns[field] ?? ''}
                  onChange={(e) => {
                    column(field, e.target.value);
                  }}
                >
                  <option value="">Not in the file</option>
                  {headers.map((h) => (
                    <option key={h} value={h}>
                      {h}
                    </option>
                  ))}
                </select>
              </label>
            ))}
            {values.map((value) => (
              <label key={value} className={styles.field}>
                <span dir="auto">Kind “{value}”</span>
                <select
                  value={mapping.kinds?.[value] ?? ''}
                  onChange={(e) => {
                    kind(value, e.target.value);
                  }}
                >
                  <option value="">Skip these rows</option>
                  {IMPORTED_KINDS.map((k) => (
                    <option key={k} value={k}>
                      {KIND_LABELS[k]}
                    </option>
                  ))}
                  <option value="tax_refund">Tax refund</option>
                </select>
              </label>
            ))}
            <label className={styles.field}>
              Currency of rows without one
              <select
                value={mapping.currency}
                onChange={(e) => {
                  setMapping({ ...mapping, currency: e.target.value as LedgerCurrency });
                }}
              >
                {CURRENCIES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <div className={styles.field}>
              <label>
                <input
                  type="checkbox"
                  checked={mapping.day_first}
                  onChange={(e) => {
                    setMapping({ ...mapping, day_first: e.target.checked });
                  }}
                />{' '}
                Day first (dd/mm/yyyy)
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={mapping.agorot}
                  onChange={(e) => {
                    setMapping({ ...mapping, agorot: e.target.checked });
                  }}
                />{' '}
                Shekel prices in agorot
              </label>
            </div>
            <div className={`${styles.bar} ${styles.wide}`}>
              <label className={styles.field}>
                Save this mapping as
                <input
                  dir="auto"
                  maxLength={60}
                  value={saveAs}
                  onChange={(e) => {
                    setSaveAs(e.target.value);
                  }}
                />
              </label>
              <Button
                disabled={saveAs.trim() === '' || save.isPending}
                onClick={() => {
                  save.mutate({ name: saveAs.trim(), mapping });
                }}
              >
                Save mapping
              </Button>
            </div>
            <div className={`${styles.wide} ${styles.preview}`}>
              {preview.problem !== null ? (
                <p className={styles.warning}>{datesIn(preview.problem)}</p>
              ) : (
                <p className={styles.note}>
                  {rowsText(valid, preview.rows.length)} can be imported ({preview.encoding},{' '}
                  {preview.delimiter === '\t' ? 'tab' : `“${preview.delimiter}”`} separated)
                  {known > 0 &&
                    `. The ledger has ${plural(known, 'row')} already: left out unless you mark it.`}
                </p>
              )}
              <table className={planner.table} aria-label="Import preview">
                <thead>
                  <tr>
                    <th scope="col">Line</th>
                    <th scope="col">Date</th>
                    <th scope="col">Kind</th>
                    <th scope="col">Symbol</th>
                    <th scope="col" className={styles.num}>
                      Units
                    </th>
                    <th scope="col" className={styles.num}>
                      Amount
                    </th>
                    <th scope="col">Skipped because</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.slice(0, all ? undefined : SHOWN).map((r) => {
                    const t = r.transaction;
                    return (
                      <tr
                        key={r.line}
                        className={
                          t === null || (r.known && !keep.includes(r.line))
                            ? styles.skipped
                            : undefined
                        }
                      >
                        <td>{format(r.line, 'count')}</td>
                        <td>{t === null ? '' : formatDay(t.day)}</td>
                        <td>{t === null ? '' : KIND_LABELS[t.kind]}</td>
                        <td>{t?.symbol ?? ''}</td>
                        <td className={styles.num}>
                          {t === null ? '' : format(t.units, 'quantity')}
                        </td>
                        <td className={styles.num}>
                          {t === null ? '' : money(t.amount, t.currency)}
                        </td>
                        <td dir="auto">
                          {r.known && (
                            <label>
                              <Badge>Already in the ledger</Badge>{' '}
                              <input
                                type="checkbox"
                                aria-label={`Import line ${format(r.line, 'count')} too`}
                                checked={keep.includes(r.line)}
                                onChange={(e) => {
                                  setKeep(
                                    e.target.checked
                                      ? [...keep, r.line]
                                      : keep.filter((line) => line !== r.line),
                                  );
                                }}
                              />{' '}
                              Import it too{' '}
                            </label>
                          )}
                          {datesIn(r.error ?? t?.warning ?? '')}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {!all && preview.rows.length > SHOWN && (
              <Button
                onClick={() => {
                  setAll(true);
                }}
              >
                {`Show all ${format(preview.rows.length, 'count')} rows`}
              </Button>
            )}
          </>
        )}
        {error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {error}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button
            onClick={() => {
              onClose();
            }}
          >
            Cancel
          </Button>
          <Button
            variant="primary"
            type="submit"
            disabled={file === null || !read || valid === 0 || commit.isPending}
          >
            {`Import ${format(valid, 'count')} rows`}
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
