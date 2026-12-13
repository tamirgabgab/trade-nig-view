import { Button } from './Button.tsx';
import { downloadCsv, type CsvTable } from './csv.ts';

interface CsvButtonProps {
  /** What the rows are, in the button's name: "exit months". */
  name: string;
  /** Built on the click, so a table that is never downloaded costs nothing. */
  table: () => CsvTable;
  /** The file's name, made on the click (its date is the day of the download); `<name>.csv`
   *  when not given (the Planner's files). */
  file?: () => string;
  /** sm in a dense header or panel (the results panel, the sidebar). */
  size?: 'sm' | 'md';
}

/** Saves a table as a CSV file (the Planner's results, LP10's exports). */
export function CsvButton({ name, table, file, size = 'md' }: CsvButtonProps) {
  return (
    <Button
      aria-label={`Download CSV: ${name}`}
      size={size}
      onClick={() => {
        downloadCsv(table(), file?.() ?? `${name}.csv`);
      }}
    >
      Download CSV
    </Button>
  );
}
