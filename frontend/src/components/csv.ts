import { useUiStore } from '../store/uiStore.ts';
import { downloadBlob } from './downloadBlob.ts';
import { amountsHidden } from './formatNumber.ts';

export type CsvCell = string | number | boolean | null;

/** A table for a file: its headers and its rows. */
export interface CsvTable {
  headers: readonly string[];
  rows: readonly (readonly CsvCell[])[];
}

/** The named fields of each row, the names being the headers. */
export function fields<T>(rows: readonly T[], keys: readonly (keyof T & string)[]): CsvTable {
  return { headers: keys, rows: rows.map((row) => keys.map((key) => row[key] as CsvCell)) };
}

/** The byte-order mark: with it Excel reads the file as UTF-8. */
const BOM = String.fromCharCode(0xfeff);

/** A text cell: never the start of a formula, and quoted when it would break the row. */
function text(value: string): string {
  // A spreadsheet runs a cell that starts with one of these; an apostrophe makes it text.
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

/** A number as JavaScript writes it, which reads back as the same number (full precision); a
 *  missing value (null, NaN, an infinity) is an empty cell. */
function cell(value: CsvCell): string {
  if (value === null) return '';
  if (typeof value === 'number') return Number.isFinite(value) ? String(value) : '';
  if (typeof value === 'boolean') return String(value);
  return text(value);
}

/**
 * Rows as a CSV file Excel opens as it is: UTF-8 with a byte-order mark, CRLF line ends, the
 * numbers raw (no thousands separators, no symbols) and the dates as they come (ISO).
 */
export function toCsv(headers: readonly string[], rows: readonly (readonly CsvCell[])[]): string {
  const line = (cells: readonly CsvCell[]) => cells.map(cell).join(',');
  return `${BOM}${[headers, ...rows].map((row) => `${line(row)}\r\n`).join('')}`;
}

/** Rows as the clipboard's text that a spreadsheet pastes into its cells (DP1): a tab between two,
 *  the same numbers and the same care of a formula as a file's; a line break in a text is a space. */
export function toTsv({ headers, rows }: CsvTable): string {
  const line = (cells: readonly CsvCell[]) =>
    cells.map((c) => cell(typeof c === 'string' ? c.replace(/[\t\r\n]+/g, ' ') : c)).join('\t');
  return [headers, ...rows].map(line).join('\r\n');
}

/** A bar's or an event's time for a file: a day ('YYYY-MM-DD') as it is, UTC epoch seconds in
 *  ISO 8601 UTC (`2026-12-12T14:30:00Z`, the milliseconds only when there are some). */
export function csvTime(time: string | number | null): string | null {
  if (time === null || typeof time === 'string') return time;
  return new Date(time * 1000).toISOString().replace('.000Z', 'Z');
}

/** `<parts>_<today>.csv` (LP10): what and when, `AAPL_1D_bars_2026-12-13.csv`; today is the
 *  local day, and a character a file name cannot hold is a dash. */
export function csvFileName(
  parts: readonly (string | null | undefined)[],
  today: Date = new Date(),
): string {
  const day = [today.getFullYear(), today.getMonth() + 1, today.getDate()]
    .map((n) => String(n).padStart(2, '0'))
    .join('-');
  // Letters and digits of any script stay (a Hebrew account's name); a part left empty goes.
  const safe = parts
    .filter((part): part is string => part != null)
    .map((part) =>
      part
        .replace(/[^\p{L}\p{N}_.-]+/gu, '-')
        .replace(/-+/g, '-')
        .replace(/^-|-$/g, ''),
    )
    .filter((part) => part !== '');
  return `${[...safe, day].join('_')}.csv`;
}

/** Saves `table` as the file `fileName`: always the full numbers. */
export function downloadCsv(table: CsvTable, fileName: string): void {
  downloadBlob(
    new Blob([toCsv(table.headers, table.rows)], { type: 'text/csv;charset=utf-8' }),
    fileName,
  );
  sayFullNumbers();
}

/** After an export: its file holds the numbers the screen hides (QW5). */
export function sayFullNumbers(): void {
  if (!amountsHidden()) return;
  useUiStore
    .getState()
    .showToast('The file holds the full numbers: amounts are hidden on the screen only.');
}
