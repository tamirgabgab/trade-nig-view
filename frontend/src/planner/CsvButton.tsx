import { Button } from '../components/Button.tsx';
import { downloadBlob } from '../components/downloadBlob.ts';
import { toCsv, type CsvCell } from './csv.ts';

interface CsvButtonProps {
  /** What the rows are, in the button's name and the file's: "exit months". */
  name: string;
  headers: readonly string[];
  /** Built on the click, so a table that is never downloaded costs nothing. */
  rows: () => readonly (readonly CsvCell[])[];
}

/** Saves a table of the results as `<name>.csv`. */
export function CsvButton({ name, headers, rows }: CsvButtonProps) {
  const download = () => {
    downloadBlob(
      new Blob([toCsv(headers, rows())], { type: 'text/csv;charset=utf-8' }),
      `${name}.csv`,
    );
  };
  return (
    <Button aria-label={`Download CSV: ${name}`} onClick={download}>
      Download CSV
    </Button>
  );
}
