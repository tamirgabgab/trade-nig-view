import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { parseSimulation } from '../api/planner.ts';
import { SIMULATION_RESULT } from '../test/plannerCompareBody.ts';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerSimulation } from './PlannerSimulation.tsx';

/** The files the Planner downloads, as `name|bytes in hex`, recorded before LP10 moved the
 *  button to components/: the move changes no byte of them. */
async function downloads(click: () => Promise<void>): Promise<string[]> {
  const blobs: Blob[] = [];
  URL.createObjectURL = (blob: Blob) => {
    blobs.push(blob);
    return 'blob:test';
  };
  URL.revokeObjectURL = vi.fn();
  const names: string[] = [];
  const spy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    names.push(this.download);
  });
  await click();
  spy.mockRestore();
  return Promise.all(
    blobs.map(async (blob, i) => {
      const bytes = new Uint8Array(await blob.arrayBuffer());
      const hex = [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');
      return `${names[i] ?? ''}|${blob.type}|${hex}`;
    }),
  );
}

describe("the Planner's CSV files", () => {
  it('are byte for byte as before LP10', async () => {
    const user = userEvent.setup();
    const rows = [
      { month: '2020-01', value: 1234.5678901234567, note: 'first, "quoted"' },
      { month: '2020-02', value: -0.1, note: '=1+1' },
      { month: '2020-03', value: 1e-7, note: null },
    ];
    render(
      <>
        <PlannerHeading csv="exit months" rows={rows} fields={['month', 'value', 'note']}>
          Exit months
        </PlannerHeading>
        <PlannerSimulation
          result={parseSimulation(SIMULATION_RESULT)}
          names={['Apartment', 'Market']}
          run={1}
        />
      </>,
    );
    const files = await downloads(async () => {
      await user.click(screen.getByRole('button', { name: 'Download CSV: exit months' }));
      await user.click(screen.getByRole('button', { name: 'Download CSV: simulation samples' }));
    });
    expect(files).toMatchSnapshot();
  });
});
