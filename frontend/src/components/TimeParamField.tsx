import { DateField } from './DateField.tsx';
import { dayToTime, timeToDay } from './timeParam.ts';

/** An indicator's time param (the Anchored VWAP's anchor, ADR 0152) as a day; a bar's exact time
 *  is picked on the chart. Emptying it unsets the param (0: nothing drawn). */
export function TimeParamField({
  label,
  value,
  onChange,
  id,
  className,
}: {
  label: string;
  value: number;
  onChange: (seconds: number) => void;
  id?: string | undefined;
  className?: string | undefined;
}) {
  return (
    <DateField
      label={label}
      value={timeToDay(value)}
      optional
      id={id}
      className={className}
      onChange={(day) => {
        onChange(dayToTime(day));
      }}
    />
  );
}
