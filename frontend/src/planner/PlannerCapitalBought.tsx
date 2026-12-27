import { DateField } from '../components/DateField.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';

/** The average day a capital at a cost share was bought (CR4). */
export function PlannerCapitalBought({
  value,
  onChange,
}: {
  value: string;
  onChange: (day: string) => void;
}) {
  return (
    <label>
      Capital bought on (optional)
      <DateField
        optional
        label="Capital bought on"
        className={panel.control}
        value={value}
        onChange={onChange}
      />
    </label>
  );
}
