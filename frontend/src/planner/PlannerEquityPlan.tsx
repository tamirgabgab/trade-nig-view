import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { type EquityPlanRequest, fetchEquityPlan } from '../api/planner.ts';
import { Card } from '../components/Card.tsx';
import { useDebounced } from '../components/lab/useDebounced.ts';
import { useEquityStore } from '../store/equityStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { type PlanView, planRequest } from './equityPlan.ts';
import styles from './Planner.module.css';
import { PlannerEquityResults } from './PlannerEquityResults.tsx';

const NAMES: Record<PlanView, string> = { espp: 'ESPP', rsu: 'RSU', together: 'Together' };

/**
 * A plan view's results (ES3 and ES4): its lots taxed a year over all of them, asked once the
 * typing stops (no job: it takes milliseconds).
 */
export function PlannerEquityPlan({ view, hidden }: { view: PlanView; hidden: boolean }) {
  const data = useEquityStore();
  const cpi = useSettingsStore((s) => s.equity.assumed_cpi_pct);
  const request = planRequest(data, view, new Date().getFullYear(), cpi);
  const asked = useDebounced(typeof request === 'string' ? null : request, 300);
  const result = useQuery({
    queryKey: ['planner', 'equity-plan', asked],
    queryFn: () => fetchEquityPlan(asked as EquityPlanRequest),
    enabled: !hidden && asked !== null,
    placeholderData: keepPreviousData,
  });
  const name = NAMES[view];
  return (
    <Card title={`${name} results`} className={styles.section}>
      {typeof request === 'string' ? (
        <p className={styles.note}>{request}</p>
      ) : result.isError ? (
        <p className={styles.note} role="alert">
          The plan could not be computed: {result.error.message}
        </p>
      ) : result.data === undefined ? (
        <p className={styles.note}>Computing…</p>
      ) : (
        <PlannerEquityResults plan={result.data} name={name} />
      )}
    </Card>
  );
}
