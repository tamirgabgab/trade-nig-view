import { notYet, useBoardCalibration, type Calibration } from '../api/evaluation.ts';
import type { ProfileId } from '../api/strategies.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import styles from './Agents.module.css';

function brier(c: Calibration): string {
  return (
    notYet(c.enough, 'independent outcomes') ??
    `Brier ${format(c.brier ?? 0, 'stat')} against ${format(c.brier_base ?? 0, 'stat')} for the base rate (${String(c.n)} forecasts)`
  );
}

/**
 * The line under a board (AG5, answer 85): the forecast's P(up) on its model's symbols against
 * whether the close a horizon on was higher, since the profile's live account started (the
 * headline) and before it.
 */
export function BoardCalibrationLine({
  profile,
  model,
}: {
  profile: ProfileId;
  model: string | null;
}) {
  const c = useBoardCalibration(profile, model).data;
  if (c === undefined || c.model === null) return null;
  return (
    <p className={styles.muted} aria-label="Forecast calibration" data-digits>
      Forecast calibration, {String(c.horizon)} bars ahead on its {String(c.symbols.length)} symbols
      ·{' '}
      {c.since === null
        ? 'no live account yet'
        : `since its account started (${formatDay(c.since)}): ${brier(c.forward)}`}{' '}
      · before: {brier(c.history)}
    </p>
  );
}
