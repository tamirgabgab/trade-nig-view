import { familyFrom, type FamilyParams } from '../api/calc.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import f from './ForecastPanel.module.css';

/**
 * A result's tests on the family were run with other Settings › Quant (or draws and seed) than
 * now (QB3's rule: a stale result is marked when its settings moved).
 */
export function FamilyStaleNote({ params }: { params: FamilyParams }) {
  const quant = useSettingsStore((s) => s.quant);
  const calculations = useSettingsStore((s) => s.calculations);
  if (JSON.stringify(params) === JSON.stringify(familyFrom(quant, calculations))) return null;
  return (
    <p className={f.note} role="note">
      <strong>Other settings:</strong> these tests on the family used other settings than Settings ›
      Quant&apos;s now; run it again to see these.
    </p>
  );
}
