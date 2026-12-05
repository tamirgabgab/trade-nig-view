import type { Agent, AgentRun } from '../api/agents.ts';
import { Badge } from '../components/Badge.tsx';
import { formatDay } from '../components/calendar.ts';

const LABELS = {
  in_sample: 'In-sample',
  partly: 'Partly in-sample',
  out_of_sample: 'Out-of-sample',
} as const;

/**
 * Each strategy's sample in an agent's run (ADR 0086): its bars against the last day of the data
 * its model was made on (a Python strategy's: the day it was saved). Within it, the results are
 * not forward evidence (PHASE5_PLAN principle 4).
 */
export function SampleMarks({
  samples,
  frozen,
}: {
  samples: AgentRun['samples'];
  frozen: Agent['frozen'];
}) {
  return samples.map((s) => {
    const python = frozen?.find((f) => f.name === s.strategy)?.strategy.kind === 'python';
    const seen = `${formatDay(s.data_until)}, the last day seen when ${python ? 'it was saved' : 'its model was made'}`;
    return (
      <Badge
        key={s.strategy}
        tone={s.sample === 'out_of_sample' ? 'neutral' : 'warning'}
        title={
          s.sample === 'out_of_sample'
            ? `Every bar traded is after ${seen}`
            : `Bars up to ${seen}: those results are not forward evidence`
        }
      >
        {samples.length > 1 ? `${s.strategy}: ` : ''}
        {LABELS[s.sample]}
      </Badge>
    );
  });
}
