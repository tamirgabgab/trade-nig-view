import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { SaidAbove } from './saidAbove.ts';
import { Warnings } from './Warnings.tsx';

const COST = 'ZZZ: no price, counted at its cost';
const [A, B] = ['AAA: price carried from 2026-11-20', 'BBB: price carried from 2026-11-20'];

describe('the warnings of a tab (DH0)', () => {
  it('folds the carried prices to a line, and keeps what puts a number off in sight', async () => {
    render(<Warnings of={[COST, A, B, A]} />);
    expect(screen.getByText(COST)).toBeVisible();
    expect(screen.getByText('AAA: price carried from 20/11/2026')).not.toBeVisible();
    await userEvent.click(screen.getByText('2 prices carried from 20/11/2026'));
    expect(screen.getByText('AAA: price carried from 20/11/2026')).toBeVisible();
    expect(screen.getByText('BBB: price carried from 20/11/2026')).toBeVisible();
  });

  it('says one carried price as it is, and does not name one day for several', () => {
    const { rerender } = render(<Warnings of={[A]} />);
    expect(screen.getByText('AAA: price carried from 20/11/2026')).toBeVisible();
    rerender(<Warnings of={[A, 'CCC: price carried from 2026-11-18']} />);
    expect(screen.getByText('2 prices carried from an earlier day')).toBeVisible();
  });

  it('leaves out, word for word, only what the page says above the tabs (DP1)', () => {
    const other = 'AAA: price carried from 2026-11-18';
    const { container, rerender } = render(
      <SaidAbove value={[COST, A]}>
        <Warnings of={[COST, A, other, 'No bars of the benchmark SPY']} />
      </SaidAbove>,
    );
    expect(container).toHaveTextContent(
      /^No bars of the benchmark SPYAAA: price carried from 18\/11\/2026$|^AAA: price carried from 18\/11\/2026No bars of the benchmark SPY$/,
    );
    rerender(<Warnings of={[COST, A]} />); // nothing above: the phone, a dialog of the app's
    expect(screen.getByText(COST)).toBeVisible();
    expect(screen.getByText('AAA: price carried from 20/11/2026')).toBeVisible();
  });

  it('is open where a decision is made', () => {
    render(<Warnings of={[A, B]} open />);
    expect(screen.getByText('BBB: price carried from 20/11/2026')).toBeVisible();
  });
});
