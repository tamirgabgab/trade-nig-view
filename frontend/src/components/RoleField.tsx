import f from './ForecastPanel.module.css';
import { ROLES, type ModelRole } from './modelRole.ts';

/** What a board's models are for (BT1): every row of the run is judged by it. */
export function RoleField({
  role: chosen,
  onChange,
}: {
  role: ModelRole;
  onChange: (role: ModelRole) => void;
}) {
  return (
    <label className={f.field}>
      What the models are for
      <select
        value={chosen}
        onChange={(event) => {
          onChange(event.target.value as ModelRole);
        }}
      >
        {Object.entries(ROLES).map(([role, name]) => (
          <option key={role} value={role}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}
