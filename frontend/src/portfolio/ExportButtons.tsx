import { Button } from '../components/Button.tsx';
import { copyText } from '../components/copyText.ts';
import { csvFileName, toTsv, type CsvTable } from '../components/csv.ts';
import { CsvButton } from '../components/CsvButton.tsx';
import { amountsHidden } from '../components/formatNumber.ts';
import { onPhone } from '../store/onPhone.ts';
import styles from './Portfolio.module.css';

/** A table of the portfolio to a file and to a spreadsheet's cells (DP1), always with the full
 *  numbers; on the computer only. `file`: what its name says, before today's day. */
export function ExportButtons({
  name,
  file,
  table,
}: {
  name: string;
  file: readonly (string | null)[];
  table: () => CsvTable;
}) {
  if (onPhone()) return null;
  return (
    <div className={styles.headingTools}>
      <CsvButton size="sm" name={name} table={table} file={() => csvFileName(file)} />
      <Button
        size="sm"
        aria-label={`Copy for Excel: ${name}`}
        title="Copy the table with its full numbers, to paste into a spreadsheet"
        onClick={() => {
          void copyText(toTsv(table()), amountsHidden() ? `${name}, with the full numbers` : name);
        }}
      >
        Copy for Excel
      </Button>
    </div>
  );
}
