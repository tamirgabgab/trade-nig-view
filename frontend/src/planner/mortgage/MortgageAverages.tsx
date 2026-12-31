import type { NewLoan } from '../../store/mortgageStore.ts';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';

type Averages = Pick<NewLoan, 'ownAverage' | 'average' | 'ownGranted' | 'granted'>;
const FROM = [
  ['published', 'The Bank of Israel’s'],
  ['typed', 'Typed'],
] as const;

/** The average rates of new mortgages the fee is discounted by, published or typed. */
export function MortgageAverages({
  id,
  name = '',
  of,
  onChange,
}: {
  id?: string | undefined;
  /** "Track 1: ", where a few of them are on screen. */
  name?: string;
  of: Averages;
  onChange: (changes: Partial<Averages>) => void;
}) {
  return (
    <>
      <PlannerSelect
        id={id}
        label={`${name}Average rate of new mortgages on the day`}
        text="Average rate now"
        value={of.ownAverage ? 'typed' : 'published'}
        options={FROM}
        onChange={(from) => {
          onChange({ ownAverage: from === 'typed' });
        }}
      />
      {of.ownAverage && (
        <PlannerField
          label={`${name}Average rate on the day % a year`}
          text="Rate now"
          unit="%"
          value={of.average}
          max={50}
          step={0.05}
          onChange={(average) => {
            onChange({ average });
          }}
        />
      )}
      <PlannerSelect
        label={`${name}Average rate of new mortgages at the grant`}
        text="Average rate at the grant"
        value={of.ownGranted ? 'typed' : 'published'}
        options={FROM}
        onChange={(from) => {
          onChange({ ownGranted: from === 'typed' });
        }}
      />
      {of.ownGranted && (
        <PlannerField
          label={`${name}Average rate at the grant % a year`}
          text="Rate at the grant"
          unit="%"
          value={of.granted}
          max={50}
          step={0.05}
          onChange={(granted) => {
            onChange({ granted });
          }}
        />
      )}
    </>
  );
}
