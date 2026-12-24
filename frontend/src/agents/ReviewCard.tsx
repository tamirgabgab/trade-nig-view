import { useAssistantInfo } from '../api/assistant.ts';
import type { Review } from '../api/claudeReviews.ts';
import { datesIn, formatDay } from '../components/calendar.ts';
import { usageText } from '../components/claudeUsage.ts';
import { EventTime } from '../components/EventTime.tsx';
import { symbolName } from '../components/symbolName.ts';
import styles from './Agents.module.css';
import { statusText } from './reviewText.ts';

/** One review (AG7, ADR 0098): its summary, observations, hypotheses and the letters' legend. */
export function ReviewCard({ review: r, label }: { review: Review; label: string }) {
  const info = useAssistantInfo();
  const legend = [
    ...Object.entries(r.records).map(([k, name]) => `record ${k.toUpperCase()}: ${name}`),
    ...Object.entries(r.symbols).map(
      ([k, symbol]) => `symbol ${k.toUpperCase()}: ${symbolName(symbol)}`,
    ),
  ];
  return (
    <article
      className={styles.ticket}
      aria-label={`Review of ${formatDay(r.made_at.slice(0, 10))}`}
    >
      <h3 className={styles.ticketTitle}>
        <EventTime time={Date.parse(r.made_at) / 1000} />{' '}
        <span className={styles.muted}>
          {r.since === null
            ? 'since each record started'
            : `since ${formatDay(r.since.slice(0, 10))}`}
        </span>
      </h3>
      <p>{datesIn(r.summary)}</p>
      {r.observations.length > 0 && (
        <>
          <h4>Observations</h4>
          <ul>
            {r.observations.map((o, i) => (
              <li key={i}>{datesIn(o)}</li>
            ))}
          </ul>
        </>
      )}
      <h4>Hypotheses</h4>
      <ul>
        {r.hypotheses.map((h) => (
          <li key={h.family}>
            <strong>{h.name}</strong>: {datesIn(h.why)}
            <br />
            <span className={styles.muted}>{statusText(h, label)} · saved as an Idea</span>
          </li>
        ))}
      </ul>
      {legend.length > 0 && (
        <p className={styles.muted}>Claude read letters, not names: {legend.join(' · ')}</p>
      )}
      <p className={styles.muted}>
        {usageText(
          r.usage,
          info.data?.models.find((m) => m.id === r.usage.model)?.label ?? r.usage.model,
        )}
      </p>
    </article>
  );
}
