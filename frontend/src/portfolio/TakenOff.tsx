import type { ExplainNumber } from '../api/explain.ts';
import { Explained } from '../explain/Explained.tsx';
import { money } from './ledgerView.ts';

/** A tax or a fee taken off a total: the minus is the row's, the number is the one explained. */
export function TakenOff({ number, value }: { number: ExplainNumber; value: number }) {
  return (
    <>
      {value > 0 && '−'}
      <Explained of={{ number }} value={value}>
        {money(value, 'ILS')}
      </Explained>
    </>
  );
}
