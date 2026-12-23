import type { Target } from './machineDraft.ts';

export interface StateOption {
  id: number;
  name: string;
}

/** A state of a machine to go to (LK14); empty where the one it was is removed. */
export function StateSelect({
  label,
  value,
  states,
  onChange,
  className,
}: {
  label: string;
  value: Target;
  states: readonly StateOption[];
  onChange: (to: number) => void;
  className: string | undefined;
}) {
  return (
    <select
      aria-label={label}
      className={className}
      value={value ?? ''}
      onChange={(e) => {
        onChange(Number(e.target.value));
      }}
    >
      {value === null && (
        <option value="" disabled>
          Pick a state
        </option>
      )}
      {states.map((s) => (
        <option key={s.id} value={s.id}>
          {s.name.trim() || `State ${String(s.id)}`}
        </option>
      ))}
    </select>
  );
}
