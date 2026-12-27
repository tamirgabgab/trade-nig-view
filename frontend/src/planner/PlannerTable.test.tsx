import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { flow, level } from './plannerColumns.ts';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';

interface Month {
  date: string;
  paid: number;
  left: number;
}
const COLUMNS: PlannerColumn<Month>[] = [
  ['Date', (m) => m.date],
  flow('Paid', (m) => m.paid),
  level('Left', (m) => m.left),
  ['Rate', () => '4%'],
];
/** `count` months from 2020-01: 10 paid in each, the balance down by 10. */
const months = (count: number): Month[] =>
  Array.from({ length: count }, (_, i) => ({
    date: `${String(2020 + Math.floor(i / 12))}-${String((i % 12) + 1).padStart(2, '0')}-15`,
    paid: 10,
    left: 1000 - 10 * (i + 1),
  }));
const cells = (row: HTMLElement | undefined) =>
  row === undefined
    ? []
    : within(row)
        .getAllByRole('cell')
        .map((cell) => cell.textContent);

describe('PlannerTable by year (UI1)', () => {
  it('folds more than a year of months: flows added up, balances the year’s last', async () => {
    const user = userEvent.setup();
    render(
      <PlannerTable
        label="Loan"
        columns={COLUMNS}
        rows={months(26)}
        dayOf={(m) => m.date}
        yearNote="Open a year for its months."
      />,
    );
    expect(screen.getByText('Open a year for its months.')).toBeVisible();
    const rows = () => screen.getAllByRole('row').slice(1);
    expect(rows().map(cells)).toEqual([
      ['2020', '₪120.00', '₪880.00', ''],
      ['2021', '₪120.00', '₪760.00', ''],
      ['2022', '₪20.00', '₪740.00', ''],
    ]);
    const year = screen.getByRole('button', { name: '2021', expanded: false });
    await user.click(year);
    expect(year).toHaveAttribute('aria-expanded', 'true');
    expect(rows()).toHaveLength(15);
    expect(cells(rows()[2])).toEqual(['2021-01-15', '₪10.00', '₪870.00', '4%']);
    await user.click(year);
    expect(rows()).toHaveLength(3);
  });

  it('opens the year of a marked day, and lets it be closed (MX3b)', async () => {
    const user = userEvent.setup();
    const table = (marked: { day: string } | null) => (
      <PlannerTable
        label="Loan"
        columns={COLUMNS}
        rows={months(26)}
        dayOf={(m) => m.date}
        marked={marked}
      />
    );
    const { rerender } = render(table(null));
    const marks = () => screen.getAllByRole('row').filter((r) => r.hasAttribute('aria-current'));
    expect(marks()).toHaveLength(0);
    rerender(table({ day: '2021-03-15' }));
    expect(marks().map((r) => cells(r)[0])).toEqual(['2021-03-15']);
    await user.click(screen.getByRole('button', { name: '2021', expanded: true }));
    expect(marks()).toHaveLength(0);
    rerender(table({ day: '2021-03-15' })); // asked for again
    expect(marks()).toHaveLength(1);
  });

  it('leaves a year of months as they are', () => {
    render(
      <PlannerTable
        label="Loan"
        columns={COLUMNS}
        rows={months(12)}
        dayOf={(m) => m.date}
        yearNote="Open a year for its months."
      />,
    );
    expect(screen.getAllByRole('row')).toHaveLength(13);
    expect(screen.queryByRole('button')).toBeNull();
    expect(screen.queryByText('Open a year for its months.')).toBeNull();
  });
});
